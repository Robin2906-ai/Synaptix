import os
import psycopg

from dotenv import load_dotenv
from openai import OpenAI
from sentence_transformers import SentenceTransformer


# ============================================
# LOAD ENVIRONMENT
# ============================================

load_dotenv()

api_key = os.getenv("OPENROUTER_API_KEY")

if not api_key:
    raise ValueError("OPENROUTER_API_KEY not found")


# ============================================
# OPENROUTER CLIENT
# ============================================

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=api_key
)


# ============================================
# EMBEDDING MODEL
# ============================================

print("Loading embedding model...")

model = SentenceTransformer("all-MiniLM-L6-v2")

print("Embedding model loaded!")


# ============================================
# RETRIEVE RELEVANT ARTICLES
# ============================================

def retrieve_articles(query, limit=5):

    # Convert user question into embedding
    query_embedding = model.encode(query)

    # Convert embedding into PostgreSQL vector format
    embedding_string = "[" + ",".join(
        str(float(value)) for value in query_embedding
    ) + "]"

    # Connect to database
    connection = psycopg.connect("dbname=technews")
    cursor = connection.cursor()

    # Semantic similarity search
    cursor.execute(
        """
        SELECT
            a.id,
            a.title,
            a.source,
            a.url,
            a.category,
            a.importance,
            a.ai_summary,
            a.beginner_explanation,
            a.why_it_matters,
            e.embedding <=> %s::vector AS distance
        FROM article_embeddings e
        JOIN articles a
            ON e.article_id = a.id
        ORDER BY e.embedding <=> %s::vector
        LIMIT %s
        """,
        (
            embedding_string,
            embedding_string,
            limit
        )
    )

    results = cursor.fetchall()

    cursor.close()
    connection.close()

    return results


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
            distance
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

    response = client.chat.completions.create(
        model="openai/gpt-4.1-mini",
        max_tokens=1200,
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
            distance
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