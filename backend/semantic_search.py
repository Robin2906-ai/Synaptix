import psycopg
from sentence_transformers import SentenceTransformer


# ============================================
# LOAD EMBEDDING MODEL
# ============================================

print("Loading embedding model...")

model = SentenceTransformer("all-MiniLM-L6-v2")

print("Model loaded!")


# ============================================
# SEARCH FUNCTION
# ============================================

def search_articles(query, limit=5):

    # Convert user's question into an embedding
    query_embedding = model.encode(query)

    # Convert embedding to PostgreSQL vector format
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
            a.category,
            a.importance,
            a.ai_summary,
            a.beginner_explanation,
            a.why_it_matters,
            e.content,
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
# TEST SEARCH
# ============================================

if __name__ == "__main__":

    question = input("\nAsk a technology question: ")

    results = search_articles(question)

    print("\n")
    print("============================================")
    print("           SEMANTIC SEARCH RESULTS")
    print("============================================")

    if not results:
        print("No relevant articles found.")

    else:

        for i, result in enumerate(results, start=1):

            (
                article_id,
                title,
                source,
                category,
                importance,
                summary,
                beginner_explanation,
                why_it_matters,
                content,
                distance
            ) = result

            print(f"\nResult #{i}")
            print("--------------------------------------------")
            print(f"Article ID: {article_id}")
            print(f"Title: {title}")
            print(f"Source: {source}")
            print(f"Category: {category}")
            print(f"Importance: {importance}/10")
            print(f"Similarity distance: {distance:.4f}")

            print("\nSummary:")
            print(summary)

            print("\nBeginner Explanation:")
            print(beginner_explanation)

    print("\n============================================")