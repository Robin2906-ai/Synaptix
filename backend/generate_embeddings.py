import os

import psycopg

from local_embeddings import get_embedding_model
from openai_config import load_project_env


def generate_embeddings():
    """Generate and store 384-dimensional embeddings for tech articles lacking one."""
    load_project_env()
    model = get_embedding_model()

    connection = psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"))
    cursor = connection.cursor()

    processed = 0
    errors = 0

    try:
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

        for article in articles:
            (
                article_id,
                title,
                description,
                ai_summary,
                beginner_explanation,
                why_it_matters,
            ) = article

            print("\n--------------------------------------------")
            print(f"Article ID: {article_id}")
            print(f"Title: {title[:100]}")
            print("--------------------------------------------")

            try:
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

                embedding = model.encode(content)
                embedding_string = "[" + ",".join(
                    str(float(value)) for value in embedding
                ) + "]"

                cursor.execute(
                    """
                    INSERT INTO article_embeddings
                    (
                        article_id,
                        content,
                        embedding
                    )
                    VALUES (%s, %s, %s::vector)
                    """,
                    (article_id, content, embedding_string),
                )
                connection.commit()
                processed += 1
                print("✅ Embedding generated and saved!")

            except Exception as error:
                errors += 1
                print(f"❌ Error: {type(error).__name__}")
                connection.rollback()
    finally:
        cursor.close()
        connection.close()

    print("\n============================================")
    print("       EMBEDDING GENERATION FINISHED")
    print("============================================")
    print(f"Processed: {processed}")
    print(f"Errors: {errors}")
    print("============================================")
    return {"processed": processed, "errors": errors}


if __name__ == "__main__":
    generate_embeddings()
