
import argparse
import math
import os

import psycopg

from chunking_engine import chunk_text
from content_cleaner import build_clean_article
from local_embeddings import get_embedding_model
from openai_config import load_project_env


def rebuild_chunk_index(apply=False):

    load_project_env()

    database_url = os.getenv(
        "DATABASE_URL",
        "dbname=technews"
    )

    processed = 0
    total_chunks = 0
    total_tokens = 0

    with psycopg.connect(database_url) as connection:

        connection.read_only = not apply

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT to_regclass(
                    'article_chunks_v2'
                )
            """)

            exists = cursor.fetchone()[0]

            if apply and exists:
                raise RuntimeError(
                    "V2 table already exists. "
                    "Refusing to overwrite."
                )

            cursor.execute("""
                SELECT
                    id,
                    title,
                    description,
                    ai_summary,
                    beginner_explanation,
                    why_it_matters
                FROM articles
                WHERE is_tech = TRUE
                ORDER BY id
            """)

            articles = cursor.fetchall()

            print(f"Articles selected: {len(articles)}")
            print(f"Apply mode: {apply}")

            if not articles:
                raise RuntimeError(
                    "No eligible articles found."
                )

            model = None

            if apply:

                model = get_embedding_model()

                cursor.execute("""
                    CREATE TABLE article_chunks_v2 (
                        chunk_id BIGSERIAL PRIMARY KEY,
                        article_id INTEGER NOT NULL
                            REFERENCES articles(id)
                            ON DELETE CASCADE,
                        chunk_index INTEGER NOT NULL,
                        content TEXT NOT NULL,
                        token_count INTEGER NOT NULL
                            CHECK (token_count > 0),
                        embedding VECTOR(384) NOT NULL,
                        created_at TIMESTAMPTZ
                            DEFAULT NOW(),
                        UNIQUE (
                            article_id,
                            chunk_index
                        )
                    )
                """)

            for article in articles:

                (
                    article_id,
                    title,
                    description,
                    summary,
                    explanation,
                    importance
                ) = article

                content = build_clean_article(
                    title=title,
                    description=description,
                    ai_summary=summary,
                    beginner_explanation=explanation,
                    why_it_matters=importance
                )

                chunks = chunk_text(content)

                if not chunks:
                    raise ValueError(
                        f"No chunks for article {article_id}"
                    )

                if apply:

                    embeddings = model.encode(
                        [
                            c["content"]
                            for c in chunks
                        ],
                        batch_size=32,
                        normalize_embeddings=True,
                        show_progress_bar=False
                    )

                    if len(embeddings) != len(chunks):
                        raise ValueError(
                            "Embedding count mismatch."
                        )

                    for chunk, embedding in zip(
                        chunks, embeddings
                    ):

                        values = [
                            float(x)
                            for x in embedding
                        ]

                        if len(values) != 384:
                            raise ValueError(
                                "Invalid dimensions."
                            )

                        if not all(
                            math.isfinite(x)
                            for x in values
                        ):
                            raise ValueError(
                                "Invalid embedding."
                            )

                        if not any(values):
                            raise ValueError(
                                "Zero embedding vector."
                            )

                        vector = "[" + ",".join(
                            map(str, values)
                        ) + "]"

                        cursor.execute("""
                            INSERT INTO article_chunks_v2 (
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
                        """, (
                            article_id,
                            chunk["chunk_index"],
                            chunk["content"],
                            chunk["token_count"],
                            vector
                        ))

                processed += 1
                total_chunks += len(chunks)

                total_tokens += sum(
                    c["token_count"]
                    for c in chunks
                )

            if apply:

                cursor.execute("""
                    CREATE INDEX
                    idx_chunks_v2_article_id
                    ON article_chunks_v2(article_id)
                """)

                cursor.execute("""
                    CREATE INDEX
                    idx_chunks_v2_embedding
                    ON article_chunks_v2
                    USING hnsw (
                        embedding vector_cosine_ops
                    )
                """)

                cursor.execute("""
                    SELECT
                        COUNT(*),
                        COUNT(DISTINCT article_id),
                        SUM(token_count)
                    FROM article_chunks_v2
                """)

                count, coverage, tokens = cursor.fetchone()

                if (
                    count != total_chunks
                    or coverage != processed
                    or tokens != total_tokens
                ):
                    raise RuntimeError(
                        "V2 validation failed."
                    )

    print("\n========== INDEX REPORT ==========")

    print(f"Articles processed: {processed}")
    print(f"Total chunks: {total_chunks}")
    print(f"Total tokens: {total_tokens}")

    if total_chunks:
        print(
            f"Average tokens: "
            f"{total_tokens / total_chunks:.2f}"
        )

    if apply:
        print("Status: V2 INDEX CREATED")
    else:
        print("Status: PREVIEW COMPLETE")

    print("Original chunk table untouched.")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Create and populate the V2 index."
    )

    args = parser.parse_args()

    try:
        rebuild_chunk_index(apply=args.apply)

    except Exception as error:

        print(
            f"Operation failed: "
            f"{type(error).__name__}"
        )

        print("Transaction aborted.")
        raise SystemExit(1)
