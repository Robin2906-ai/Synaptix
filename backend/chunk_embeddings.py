
import argparse
import math
import os

import psycopg

from chunking_engine import chunk_text
from content_cleaner import build_clean_article
from local_embeddings import get_embedding_model
from openai_config import load_project_env


def generate_chunk_embeddings(
    preview=True,
    limit=None
):

    if limit is not None and limit <= 0:
        raise ValueError("Limit must be positive.")

    load_project_env()

    database_url = os.getenv(
        "DATABASE_URL",
        "dbname=technews"
    )

    model = None

    processed = 0
    total_chunks = 0
    total_tokens = 0
    errors = 0

    with psycopg.connect(database_url) as connection:

        connection.read_only = preview

        with connection.cursor() as cursor:

            sql = """
                SELECT
                    a.id,
                    a.title,
                    a.description,
                    a.ai_summary,
                    a.beginner_explanation,
                    a.why_it_matters
                FROM articles a
                WHERE a.is_tech = TRUE
            """

            if not preview:

                sql += """
                    AND NOT EXISTS (
                        SELECT 1
                        FROM article_chunks c
                        WHERE c.article_id = a.id
                    )
                """

            sql += " ORDER BY a.id"

            if limit is not None:

                sql += " LIMIT %s"

                cursor.execute(sql, (limit,))

            else:

                cursor.execute(sql)

            articles = cursor.fetchall()

            print(
                f"Articles selected: {len(articles)}"
            )

            print(
                f"Preview mode: {preview}"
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

                    content = build_clean_article(
                        title=title,
                        description=description,
                        ai_summary=summary,
                        beginner_explanation=explanation,
                        why_it_matters=importance
                    )

                    chunks = chunk_text(content)

                    if not chunks:
                        continue

                    inserted = 0

                    if not preview:

                        if model is None:
                            model = get_embedding_model()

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

                        if len(embeddings) != len(chunks):
                            raise ValueError(
                                "Embedding count mismatch."
                            )

                        for chunk, embedding in zip(
                            chunks,
                            embeddings
                        ):

                            values = [
                                float(value)
                                for value in embedding
                            ]

                            if len(values) != 384:
                                raise ValueError(
                                    "Invalid embedding dimensions."
                                )

                            if not all(
                                math.isfinite(value)
                                for value in values
                            ):
                                raise ValueError(
                                    "Invalid embedding values."
                                )

                            vector = "[" + ",".join(
                                map(str, values)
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

                            inserted += cursor.rowcount

                        connection.commit()

                    processed += 1

                    total_chunks += (
                        len(chunks)
                        if preview
                        else inserted
                    )

                    total_tokens += sum(
                        chunk["token_count"]
                        for chunk in chunks
                    )

                except Exception as error:

                    connection.rollback()

                    errors += 1

                    print(
                        f"Article {article_id}: "
                        f"{type(error).__name__}"
                    )

    print("\n========== FINAL REPORT ==========")

    print(f"Preview mode: {preview}")
    print(f"Articles processed: {processed}")

    if preview:
        print(f"Proposed chunks: {total_chunks}")
    else:
        print(f"Inserted chunks: {total_chunks}")

    print(f"Prepared context tokens: {total_tokens}")

    if total_chunks and preview:

        print(
            f"Average tokens per chunk: "
            f"{total_tokens / total_chunks:.2f}"
        )

    print(f"Errors: {errors}")

    return {
        "processed": processed,
        "chunks": total_chunks,
        "tokens": total_tokens,
        "errors": errors
    }


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Insert chunks for unindexed articles only."
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None
    )

    args = parser.parse_args()

    result = generate_chunk_embeddings(
        preview=not args.apply,
        limit=args.limit
    )

    raise SystemExit(
        1 if result["errors"] else 0
    )
