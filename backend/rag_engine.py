import os
import psycopg

from local_embeddings import get_embedding_model
from openai_config import OPENAI_MODEL, get_openai_client, load_project_env


# ============================================
# OPENAI CLIENT
# ============================================

client = None
MODEL = OPENAI_MODEL


def _get_client():
    global client
    if client is None:
        client = get_openai_client()
    return client


# ============================================
# RETRIEVE RELEVANT ARTICLES
# ============================================

# Cosine distance above which a story is treated as unrelated. On a 60-document
# mixed corpus with all-MiniLM-L6-v2, 0.72 kept a relevant story for 20 of 22
# questions and rejected all 10 off-topic ones; 0.80 rejected 9 and 0.85 only 6.
# Recalibrate against labeled questions on the real corpus.
DEFAULT_MAX_DISTANCE = 0.72
# How much distance an old story is charged when the reader asks for news.
RECENCY_WEIGHT = 0.25
RECENCY_DAYS = 14
# News questions also accept stories filed under the topic or company named,
# because one short question can sit far from a very specific story.
LABEL_DAYS = 30

ARTICLE_FIELDS = """
    a.id, a.title, a.source, a.url, a.category, a.importance,
    a.ai_summary, a.beginner_explanation, a.why_it_matters
"""


def max_distance():
    try:
        value = float(os.getenv("SYNAPTIX_MAX_ARTICLE_DISTANCE", ""))
    except ValueError:
        return DEFAULT_MAX_DISTANCE
    return value if 0 < value <= 2 else DEFAULT_MAX_DISTANCE


def _connect():
    load_project_env()
    return psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"), connect_timeout=5)


def latest_articles(limit=5):
    """Newest stories for questions about the news in general, with no topic."""
    with _connect() as connection, connection.cursor() as cursor:
        cursor.execute(f"""
            SELECT {ARTICLE_FIELDS}, NULL::float8 AS distance, a.published_at
            FROM articles a
            WHERE a.is_tech = TRUE AND a.published_at IS NOT NULL
            ORDER BY a.published_at DESC, a.importance DESC NULLS LAST, a.id DESC
            LIMIT %s
        """, (limit,))
        return cursor.fetchall()


def retrieve_articles(query, limit=5, *, recent=False, labels=()):
    """Related stories, nearest first. Unrelated stories are left out.

    With recent=True, age counts against a story, so a fresh report outranks a
    slightly closer old one. Undated stories are treated as old. Labels are
    patterns that must all match a recent story's topic, companies, technologies
    or source; such a story counts as just close enough to include.
    """
    query_embedding = get_embedding_model().encode(query)
    embedding_string = "[" + ",".join(
        str(float(value)) for value in query_embedding
    ) + "]"

    labels = list(labels) if recent else []
    cutoff = max_distance()

    with _connect() as connection, connection.cursor() as cursor:
        cursor.execute(f"""
            SELECT id, title, source, url, category, importance, ai_summary,
                   beginner_explanation, why_it_matters, distance, published_at
            FROM (
                SELECT {ARTICLE_FIELDS},
                       e.embedding <=> %s::vector AS distance, a.published_at,
                       (cardinality(%s::text[]) > 0
                        AND a.published_at >= (CURRENT_TIMESTAMP AT TIME ZONE 'UTC') - make_interval(days => %s)
                        AND lower(concat_ws(' | ', a.category, a.source, array_to_string(a.companies, ' | '),
                                            array_to_string(a.technologies, ' | '))) ~ ALL(%s::text[])) AS labelled
                FROM article_embeddings e
                JOIN articles a ON e.article_id = a.id
                WHERE a.is_tech = TRUE AND e.embedding IS NOT NULL
            ) related
            WHERE distance <= %s OR labelled
            ORDER BY LEAST(distance, %s) + %s * (1 - exp(-LEAST(100, COALESCE(GREATEST(0, extract(epoch FROM
                (CURRENT_TIMESTAMP AT TIME ZONE 'UTC') - published_at)) / 86400.0 / %s, 100))::float8)), id DESC
            LIMIT %s
        """, (embedding_string, labels, LABEL_DAYS, labels, cutoff, cutoff, RECENCY_WEIGHT if recent else 0.0,
              RECENCY_DAYS, limit))
        return cursor.fetchall()


def article_dates(ids):
    """Publication times by article ID, for retrieval paths that omit them."""
    if not ids:
        return {}
    with _connect() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT id, published_at FROM articles WHERE id = ANY(%s)", (list(ids),))
        return dict(cursor.fetchall())


# ============================================
# BUILD CONTEXT FOR LLM
# ============================================

def build_context(results):

    context_parts = []

    for i, article in enumerate(results, start=1):

        (
            article_id,
            title,
            source,
            url,
            category,
            importance,
            summary,
            beginner_explanation,
            why_it_matters,
            distance,
            published_at
        ) = article

        context = f"""
ARTICLE {i}

Article ID:
{article_id}

Title:
{title}

Source:
{source}

URL:
{url}

Category:
{category}

Published:
{published_at or "Unknown"}

Importance:
{importance}/10

Summary:
{summary}

Beginner Explanation:
{beginner_explanation}

Why It Matters:
{why_it_matters}
"""

        context_parts.append(context)

    return "\n".join(context_parts)


# ============================================
# GENERATE GROUNDED RAG ANSWER
# ============================================

def generate_answer(question, context):

    response = _get_client().chat.completions.create(
        store=False,
        model=MODEL,
        max_completion_tokens=1200,
        messages=[
            {
                "role": "system",
                "content": """
You are an AI technology intelligence assistant.

Answer the user's question using ONLY the provided
article context.

Each article has a number such as ARTICLE 1,
ARTICLE 2, etc.

CITATION RULES:

1. When making a factual claim based on an article,
   cite the article using [Article 1], [Article 2], etc.

2. Only cite an article if the information actually
   comes from that article.

3. Do not invent citations.

4. Do not create article numbers that do not exist.

5. If multiple articles support a statement,
   cite all relevant articles.

6. If the provided context does not contain enough
   information, clearly say that there is not enough
   information available in the retrieved articles.

7. Do not use outside knowledge.

8. Explain technical concepts in simple language.

9. Separate confirmed information from interpretation.

10. Do not make unsupported predictions.

11. Keep the answer concise but informative.

12. Do not mention that you are an AI model.

13. Do not use markdown tables.

14. Do not create URLs yourself.

The user may be a technology fresher, so explain
technical terms when necessary.
"""
            },
            {
                "role": "user",
                "content": f"""
USER QUESTION:

{question}


ARTICLE CONTEXT:

{context}


Using ONLY the article context above, answer
the user's question.

Remember to cite factual statements using
[Article 1], [Article 2], etc.
"""
            }
        ]
    )

    answer = response.choices[0].message.content

    if not answer:
        raise ValueError("LLM returned an empty response")

    return answer


# ============================================
# COMPLETE RAG PIPELINE
# ============================================

def answer_question(question):

    print("\n🔎 Searching relevant articles...")

    results = retrieve_articles(question)

    if not results:

        return (
            "I could not find any relevant technology articles.",
            []
        )

    print(f"📚 Retrieved {len(results)} articles")

    # Build context from retrieved articles
    context = build_context(results)

    print("🤖 Generating grounded answer...")

    # Generate answer using retrieved context
    answer = generate_answer(
        question,
        context
    )

    # Prepare source information
    sources = []

    for i, article in enumerate(results, start=1):

        (
            article_id,
            title,
            source,
            url,
            category,
            importance,
            summary,
            beginner_explanation,
            why_it_matters,
            distance,
            published_at
        ) = article

        sources.append(
            {
                "number": i,
                "article_id": article_id,
                "title": title,
                "source": source,
                "url": url,
                "category": category,
                "distance": distance
            }
        )

    return answer, sources


# ============================================
# TEST RAG SYSTEM
# ============================================

if __name__ == "__main__":

    print("\n============================================")
    print("          TECH INTELLIGENCE RAG")
    print("============================================")

    question = input("\nAsk a technology question: ")

    try:

        answer, sources = answer_question(question)

        # ----------------------------------------
        # ANSWER
        # ----------------------------------------

        print("\n============================================")
        print("                  ANSWER")
        print("============================================")

        print(answer)

        # ----------------------------------------
        # SOURCES
        # ----------------------------------------

        print("\n============================================")
        print("                  SOURCES")
        print("============================================")

        if sources:

            for source in sources:

                print(
                    f"\n[Article {source['number']}] "
                    f"{source['title']}"
                )

                print(
                    f"Source: {source['source']}"
                )

                print(
                    f"Category: {source['category']}"
                )

                print(
                    f"URL: {source['url']}"
                )

                print(
                    f"Similarity distance: "
                    f"{source['distance']:.4f}"
                )

        else:

            print("No sources found.")

        print("\n============================================")
        print("              RAG TEST COMPLETE")
        print("============================================")

    except Exception as e:

        print("\n============================================")
        print("                  ERROR")
        print("============================================")

        print(e)

        print("============================================")