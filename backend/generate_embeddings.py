import psycopg
from sentence_transformers import SentenceTransformer


# ============================================
# LOAD EMBEDDING MODEL
# ============================================

print("\nLoading embedding model...")

model = SentenceTransformer("all-MiniLM-L6-v2")

print("Embedding model loaded!")


# ============================================
# CONNECT TO DATABASE
# ============================================

connection = psycopg.connect("dbname=technews")
cursor = connection.cursor()


# ============================================
# GET ARTICLES THAT NEED EMBEDDINGS
# ============================================

cursor.execute(
    """
    SELECT
        a.id,
        a.title,
        a.description,
        a.ai_summary,
        a.beginner_explanation,
        a.why_it_matters
    FROM articles a
    LEFT JOIN article_embeddings e
        ON a.id = e.article_id
    WHERE a.is_tech = TRUE
      AND e.article_id IS NULL
    ORDER BY a.id
    """
)

articles = cursor.fetchall()

print("\n============================================")
print("       EMBEDDING GENERATION STARTED")
print("============================================")

print(f"Articles waiting for embeddings: {len(articles)}")


# ============================================
# GENERATE EMBEDDINGS
# ============================================

processed = 0
errors = 0

for article in articles:

    (
        article_id,
        title,
        description,
        ai_summary,
        beginner_explanation,
        why_it_matters
    ) = article

    print("\n--------------------------------------------")
    print(f"Article ID: {article_id}")
    print(f"Title: {title[:100]}")
    print("--------------------------------------------")

    try:

        # Combine useful information about the article.
        content = f"""
Title:
{title}

Description:
{description or ""}

Summary:
{ai_summary or ""}

Beginner Explanation:
{beginner_explanation or ""}

Why It Matters:
{why_it_matters or ""}
"""

        # Generate 384-dimensional embedding.
        embedding = model.encode(content)

        # Convert numpy array to PostgreSQL vector format.
        embedding_string = "[" + ",".join(
            str(float(value)) for value in embedding
        ) + "]"

        # Save embedding.
        cursor.execute(
            """
            INSERT INTO article_embeddings
            (
                article_id,
                content,
                embedding
            )
            VALUES
            (
                %s,
                %s,
                %s::vector
            )
            """,
            (
                article_id,
                content,
                embedding_string
            )
        )

        connection.commit()

        processed += 1

        print("✅ Embedding generated and saved!")

    except Exception as e:

        errors += 1

        print(f"❌ Error: {e}")

        connection.rollback()


# ============================================
# CLOSE DATABASE
# ============================================

cursor.close()
connection.close()


# ============================================
# FINAL REPORT
# ============================================

print("\n")
print("============================================")
print("       EMBEDDING GENERATION FINISHED")
print("============================================")

print(f"Processed: {processed}")
print(f"Errors: {errors}")

print("============================================")