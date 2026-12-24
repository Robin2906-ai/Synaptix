
import os
import math
import re
import time

import psycopg
from psycopg.rows import dict_row

from openai_config import load_project_env
from chunk_retrieval import get_query_embedding


# ==========================================
# CONFIGURATION
# ==========================================

RRF_K = 60
CANDIDATE_LIMIT = 30
MIN_SIMILARITY = 0.45

STOP_WORDS = {
    "what", "is", "are", "the", "a", "an",
    "of", "in", "on", "for", "and", "or",
    "how", "why", "does", "do", "did",
    "can", "could", "would", "should",
    "me", "about", "tell", "explain",
    "please", "to", "with", "it",
    "make", "made", "making",
    "get", "give", "find",
    "use", "using", "used",
    "know", "want", "need",
    "show", "best", "good",
    "new", "different", "many"
}


# ==========================================
# KEYWORD EXTRACTION
# ==========================================

def extract_keywords(question):

    words = re.findall(
        r"[a-zA-Z0-9]+",
        question.lower()
    )

    keywords = [
        word for word in words
        if word not in STOP_WORDS
        and len(word) >= 2
    ]

    return list(dict.fromkeys(keywords))[:20]


# ==========================================
# SEMANTIC SEARCH
# ==========================================

def semantic_search(cursor, vector):

    cursor.execute(
        """
        SELECT
            c.chunk_id,
            c.article_id,
            c.chunk_index,
            c.content,
            c.token_count,
            a.title,
            a.source,
            a.url,
            a.category,

            1 - (
                c.embedding <=> %s::vector
            ) AS similarity

        FROM article_chunks_v2 c

        JOIN articles a
            ON a.id = c.article_id

        WHERE a.is_tech = TRUE

        ORDER BY
            c.embedding <=> %s::vector,
            c.chunk_id

        LIMIT %s
        """,
        (
            vector,
            vector,
            CANDIDATE_LIMIT
        )
    )

    results = cursor.fetchall()

    return [
        row for row in results
        if row["similarity"] is not None
        and row["similarity"] >= MIN_SIMILARITY
    ]


# ==========================================
# STRICT KEYWORD SEARCH
# ==========================================

def keyword_search(cursor, question, *, relaxed=False):

    keywords = extract_keywords(question)

    if not keywords:
        return []

    # Keep strict matching as the default. The alternative prioritizes full
    # coverage while allowing some terms to be absent on longer questions.
    # Candidate recall is not answer correctness; the downstream gate still applies.
    if relaxed and len(keywords) >= 3:
        return coverage_keyword_search(cursor, keywords)
    search_query = " & ".join(keywords)

    cursor.execute(
        """
        WITH keyword_query AS (

            SELECT to_tsquery(
                'simple',
                %s
            ) AS query

        ),

        documents AS (

            SELECT
                c.chunk_id,
                c.article_id,
                c.chunk_index,
                c.content,
                c.token_count,
                a.title,
                a.source,
                a.url,
                a.category,

                setweight(
                    to_tsvector(
                        'simple',
                        COALESCE(a.title, '')
                    ),
                    'A'
                )

                ||

                setweight(
                    to_tsvector(
                        'simple',
                        COALESCE(c.content, '')
                    ),
                    'D'
                ) AS document

            FROM article_chunks_v2 c

            JOIN articles a
                ON a.id = c.article_id

            WHERE a.is_tech = TRUE

        )

        SELECT
            documents.chunk_id,
            documents.article_id,
            documents.chunk_index,
            documents.content,
            documents.token_count,
            documents.title,
            documents.source,
            documents.url,
            documents.category,

            ts_rank_cd(
                documents.document,
                keyword_query.query
            ) AS keyword_score

        FROM documents

        CROSS JOIN keyword_query

        WHERE documents.document
            @@ keyword_query.query

        ORDER BY
            keyword_score DESC,
            chunk_id

        LIMIT %s
        """,
        (
            search_query,
            CANDIDATE_LIMIT
        )
    )

    return cursor.fetchall()



def coverage_keyword_search(cursor, keywords):
    minimum = max(2, math.ceil(len(keywords) * 0.6))
    cursor.execute("""
        WITH keyword_query AS (
            SELECT to_tsquery('simple', %s) AS query
        ), documents AS (
            SELECT c.chunk_id, c.article_id, c.chunk_index, c.content, c.token_count,
                   a.title, a.source, a.url, a.category,
                   setweight(to_tsvector('simple', COALESCE(a.title, '')), 'A') ||
                   setweight(to_tsvector('simple', COALESCE(c.content, '')), 'D') AS document
            FROM article_chunks_v2 c JOIN articles a ON a.id = c.article_id
            WHERE a.is_tech = TRUE
        )
        SELECT d.chunk_id, d.article_id, d.chunk_index, d.content, d.token_count,
               d.title, d.source, d.url, d.category, matches.coverage AS keyword_coverage,
               ts_rank_cd(d.document, q.query) AS keyword_score
        FROM documents d CROSS JOIN keyword_query q
        CROSS JOIN LATERAL (
            SELECT count(*) AS coverage FROM unnest(%s::text[]) AS terms(term)
            WHERE d.document @@ plainto_tsquery('simple', terms.term)
        ) matches
        WHERE d.document @@ q.query AND matches.coverage >= %s
        ORDER BY matches.coverage DESC, keyword_score DESC, d.chunk_id
        LIMIT %s
    """, (" | ".join(keywords), keywords, minimum, CANDIDATE_LIMIT))
    return cursor.fetchall()


# ==========================================
# RECIPROCAL RANK FUSION
# ==========================================

def reciprocal_rank_fusion(
    semantic_results,
    keyword_results,
    k=RRF_K
):

    combined = {}

    rankings = [
        ("semantic", semantic_results),
        ("keyword", keyword_results)
    ]

    for search_type, results in rankings:

        for rank, result in enumerate(
            results,
            start=1
        ):

            chunk_id = result["chunk_id"]

            if chunk_id not in combined:

                combined[chunk_id] = {
                    **result,
                    "rrf_score": 0.0,
                    "semantic_rank": None,
                    "keyword_rank": None
                }

            combined[chunk_id]["rrf_score"] += (
                1 / (k + rank)
            )

            combined[chunk_id][
                f"{search_type}_rank"
            ] = rank

            if "similarity" in result:

                combined[chunk_id]["similarity"] = (
                    result["similarity"]
                )

            if "keyword_score" in result:

                combined[chunk_id]["keyword_score"] = (
                    result["keyword_score"]
                )

    return sorted(
        combined.values(),
        key=lambda item: (
            -item["rrf_score"],
            item["chunk_id"]
        )
    )


# ==========================================
# COMPLETE HYBRID RETRIEVAL
# ==========================================

def retrieve_hybrid(question, limit=10, *, relaxed=None):

    if not isinstance(question, str):

        raise TypeError(
            "Question must be a string."
        )

    question = question.strip()

    if not question:

        raise ValueError(
            "Question cannot be empty."
        )

    if type(limit) is not int:

        raise TypeError(
            "Limit must be an integer."
        )

    if not 1 <= limit <= CANDIDATE_LIMIT:

        raise ValueError(
            "Invalid retrieval limit."
        )

    load_project_env()

    database_url = os.getenv(
        "DATABASE_URL",
        "dbname=technews"
    )

    if relaxed is None:
        relaxed = os.getenv("SYNAPTIX_RELAXED_KEYWORDS") == "1"
    if type(relaxed) is not bool:
        raise ValueError("Invalid keyword retrieval mode.")
    vector = get_query_embedding(question)

    with psycopg.connect(
        database_url,
        row_factory=dict_row,
        connect_timeout=5
    ) as connection:

        connection.read_only = True

        with connection.cursor() as cursor:

            semantic_results = semantic_search(
                cursor,
                vector
            )

            keyword_results = keyword_search(
                cursor,
                question,
                relaxed=relaxed
            )

    results = reciprocal_rank_fusion(
        semantic_results,
        keyword_results
    )

    return results[:limit]


# ==========================================
# RETRIEVAL TEST
# ==========================================

def main():

    test_queries = {
        "Q01": "Explain NVIDIA CUDA",
        "Q02": "What is CXL technology?",
        "Q03": "Explain Samsung PIM",
        "Q04": "How to make chocolate cake?"
    }

    print("\n======================================")
    print("       SYNAPTIX HYBRID RAG V1.1")
    print("======================================")

    # Exclude initial model loading from timings.
    get_query_embedding("Embedding warmup")

    total_candidates = 0
    total_tokens = 0
    rejected_queries = 0

    for test_id, question in test_queries.items():

        started = time.perf_counter()

        results = retrieve_hybrid(question)

        elapsed = (
            time.perf_counter() - started
        ) * 1000

        context_tokens = sum(
            int(item["token_count"] or 0)
            for item in results
        )

        total_candidates += len(results)
        total_tokens += context_tokens

        print("\n================================")
        print(f"TEST: {test_id}")
        print("================================")

        print(f"Candidates: {len(results)}")
        print(f"Context tokens: {context_tokens}")
        print(f"Latency: {elapsed:.2f} ms")

        if not results:

            rejected_queries += 1

            print("Status: NO LOCAL EVIDENCE")

            continue

        print("Status: CANDIDATES FOUND")

        for item in results[:5]:

            print("\n--------------------------------")

            print(f"Chunk ID: {item['chunk_id']}")
            print(f"Title: {item['title']}")

            print(
                f"RRF Score: "
                f"{item['rrf_score']:.6f}"
            )

            print(
                f"Semantic rank: "
                f"{item['semantic_rank']}"
            )

            print(
                f"Keyword rank: "
                f"{item['keyword_rank']}"
            )

            similarity = item.get("similarity")

            if similarity is not None:

                print(
                    f"Similarity: {similarity:.4f}"
                )

            print(
                f"Tokens: {item['token_count']}"
            )

    print("\n================================")
    print("          FINAL SUMMARY")
    print("================================")

    print(f"Questions tested: {len(test_queries)}")
    print(f"Total candidates: {total_candidates}")
    print(f"Total context tokens: {total_tokens}")
    print(f"Rejected queries: {rejected_queries}")

    print("\nPaid LLM calls: 0")
    print("Database modifications: 0")
    print("Manual relevance review required.")


if __name__ == "__main__":

    main()
