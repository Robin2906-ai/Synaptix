
import os
import re
import math
from collections import Counter

import psycopg
from psycopg.rows import dict_row

from openai_config import load_project_env
from local_embeddings import get_embedding_model


# Retrieval configuration
EMBEDDING_DIMENSIONS = 384
MIN_SIMILARITY = 0.45
RELATIVE_THRESHOLD = 0.70
MAX_CHUNKS_PER_ARTICLE = 2


def get_query_embedding(question):
    model = get_embedding_model()

    embedding = model.encode(
        question,
        normalize_embeddings=True
    ).tolist()

    if len(embedding) != EMBEDDING_DIMENSIONS:
        raise ValueError("Invalid embedding dimensions.")

    if not all(math.isfinite(x) for x in embedding):
        raise ValueError("Invalid embedding values.")

    return "[" + ",".join(map(str, embedding)) + "]"


def fetch_candidates(question, candidate_limit=30):
    load_project_env()

    query_vector = get_query_embedding(question)

    database_url = os.getenv(
        "DATABASE_URL", "dbname=technews"
    )

    sql = """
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
            c.embedding <=> %s::vector AS distance
        FROM article_chunks c
        JOIN articles a
            ON a.id = c.article_id
        WHERE a.is_tech = TRUE
        ORDER BY distance ASC
        LIMIT %s
    """

    with psycopg.connect(
        database_url,
        row_factory=dict_row
    ) as connection:

        connection.read_only = True

        with connection.cursor() as cursor:
            cursor.execute(
                sql,
                (query_vector, candidate_limit)
            )

            return cursor.fetchall()


def normalize_content(content):
    return re.sub(
        r"\s+", " ", content.lower()
    ).strip()


def select_chunks(
    candidates,
    limit=5,
    min_similarity=MIN_SIMILARITY,
    token_budget=2000,
    max_per_article=MAX_CHUNKS_PER_ARTICLE
):
    if limit <= 0 or token_budget <= 0:
        return []

    selected = []
    seen_content = set()
    article_counts = Counter()
    used_tokens = 0

    # Remove invalid candidates.
    valid_candidates = [
        chunk for chunk in candidates
        if chunk.get("distance") is not None
        and math.isfinite(float(chunk["distance"]))
        and chunk.get("content")
        and int(chunk.get("token_count", 0)) > 0
    ]

    ranked = sorted(
        valid_candidates,
        key=lambda item: float(item["distance"])
    )

    if not ranked:
        return []

    # Calculate strongest available match.
    best_similarity = 1.0 - float(
        ranked[0]["distance"]
    )

    # Reject insufficient local evidence.
    minimum_threshold = max(
        min_similarity,
        MIN_SIMILARITY
    )

    if best_similarity < minimum_threshold:
        return []

    # Dynamically adjust relevance threshold.
    adaptive_threshold = max(
        minimum_threshold,
        best_similarity * RELATIVE_THRESHOLD
    )

    for chunk in ranked:

        if len(selected) >= limit:
            break

        similarity = 1.0 - float(
            chunk["distance"]
        )

        # Reject irrelevant chunks.
        if similarity < adaptive_threshold:
            continue

        content = normalize_content(
            chunk["content"]
        )

        # Remove exact duplicates.
        if not content or content in seen_content:
            continue

        article_id = chunk["article_id"]

        # Prevent excessive context from one article.
        if article_counts[article_id] >= max_per_article:
            continue

        tokens = int(chunk["token_count"])

        # Enforce context budget.
        if used_tokens + tokens > token_budget:
            continue

        result = dict(chunk)

        result["similarity"] = round(
            similarity, 4
        )

        result["adaptive_threshold"] = round(
            adaptive_threshold, 4
        )

        selected.append(result)

        seen_content.add(content)
        article_counts[article_id] += 1
        used_tokens += tokens

    return selected


def retrieve_chunks(
    question,
    limit=5,
    min_similarity=MIN_SIMILARITY,
    token_budget=2000
):
    if not isinstance(question, str):
        raise TypeError("Question must be a string.")

    question = question.strip()

    if not question:
        raise ValueError("Question cannot be empty.")

    if not 0 <= limit <= 50:
        raise ValueError(
            "Limit must be between 0 and 50."
        )

    if not 0 <= min_similarity <= 1:
        raise ValueError(
            "Invalid similarity threshold."
        )

    if token_budget < 0:
        raise ValueError("Invalid token budget.")

    if limit == 0 or token_budget == 0:
        return []

    candidate_limit = min(
        max(limit * 6, 20),
        300
    )

    candidates = fetch_candidates(
        question,
        candidate_limit
    )

    return select_chunks(
        candidates,
        limit=limit,
        min_similarity=min_similarity,
        token_budget=token_budget
    )


def main():
    question = input(
        "Enter your test question: "
    )

    results = retrieve_chunks(question)

    print("\n========== CHUNK RETRIEVAL ==========")

    print(f"Retrieved chunks: {len(results)}")

    total_tokens = sum(
        item["token_count"] for item in results
    )

    print(f"Context tokens: {total_tokens}")

    if not results:
        print("Status: INSUFFICIENT LOCAL EVIDENCE")
        print("Recommendation: Consider web research.")
        return

    print("Status: RELEVANT CHUNKS FOUND")

    print(
        f"Adaptive threshold: "
        f"{results[0]['adaptive_threshold']}"
    )

    for item in results:
        print("\n--------------------------------")
        print(f"Chunk ID: {item['chunk_id']}")
        print(f"Article ID: {item['article_id']}")
        print(f"Title: {item['title']}")
        print(f"Similarity: {item['similarity']}")
        print(f"Tokens: {item['token_count']}")
        print(f"Content: {item['content'][:250]}")


if __name__ == "__main__":
    main()
