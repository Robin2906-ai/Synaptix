import psycopg

from chunking_engine import chunk_text
from local_embeddings import get_embedding_model


def generate_chunk_embeddings():

    model = get_embedding_model()

    processed = 0
    total_chunks = 0
    errors = 0

    with psycopg.connect("dbname=technews") as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT
                    a.id,
                    a.title,
                    a.description,
                    a.ai_summary,
                    a.beginner_explanation,
                    a.why_it_matters
                FROM articles a
                WHERE a.is_tech = TRUE
                AND NOT EXISTS (
                    SELECT 1
                    FROM article_chunks c
                    WHERE c.article_id = a.id
                )
                ORDER BY a.id
            """)

            articles = cursor.fetchall()

            print(
                f"Articles waiting: {len(articles)}"
            )

            for article in articles:

                (
                    article_id,
                    title,
                    description,
                    summary,
                    explanation,
                    importance
                ) = article

                try:

                    content = f"""
Title: {title or ""}

Description: {description or ""}

Summary: {summary or ""}

Beginner explanation: {explanation or ""}

Why it matters: {importance or ""}
"""

                    chunks = chunk_text(content)

                    if not chunks:
                        continue

                    texts = [
                        chunk["content"]
                        for chunk in chunks
                    ]

                    embeddings = model.encode(
                        texts,
                        batch_size=32,
                        normalize_embeddings=True,
                        show_progress_bar=False
                    )

                    for chunk, embedding in zip(
                        chunks,
                        embeddings
                    ):

                        vector = "[" + ",".join(
                            str(float(value))
                            for value in embedding
                        ) + "]"

                        cursor.execute("""
                            INSERT INTO article_chunks (
                                article_id,
                                chunk_index,
                                content,
                                token_count,
                                embedding
                            )
                            VALUES (
                                %s, %s, %s, %s,
                                %s::vector
                            )
                            ON CONFLICT (
                                article_id,
                                chunk_index
                            )
                            DO NOTHING
                        """, (
                            article_id,
                            chunk["chunk_index"],
                            chunk["content"],
                            chunk["token_count"],
                            vector
                        ))

                    connection.commit()

                    processed += 1
                    total_chunks += len(chunks)

                    print(
                        f"Article {article_id}: "
                        f"{len(chunks)} chunks generated"
                    )

                except Exception as error:

                    connection.rollback()

                    errors += 1

                    print(
                        f"Article {article_id}: {type(error).__name__}"
                    )

    print("\n========== FINAL REPORT ==========")

    print(f"Articles processed: {processed}")
    print(f"Chunks generated: {total_chunks}")
    print(f"Errors: {errors}")


if __name__ == "__main__":

    generate_chunk_embeddings()
