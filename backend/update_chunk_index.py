"""Incrementally populate existing V2 index without replacing or deleting rows."""
import argparse
import math
import os


def update_chunk_index(*, apply=False, limit=100):
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise ValueError("Limit must be between 1 and 1000.")

    import psycopg
    from chunking_engine import chunk_text
    from content_cleaner import build_clean_article
    from local_embeddings import get_embedding_model
    from openai_config import load_project_env

    load_project_env()
    model = None
    report = {"processed": 0, "chunks": 0, "errors": 0}
    with psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews")) as conn:
        conn.read_only = not apply
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('article_chunks_v2')")
            if not cur.fetchone()[0]:
                raise RuntimeError("V2 index missing. Run the existing rebuild preview before creating it.")
            cur.execute("""
                SELECT a.id, a.title, a.description, a.ai_summary,
                       a.beginner_explanation, a.why_it_matters
                FROM articles a
                WHERE a.is_tech = TRUE
                  AND NOT EXISTS (SELECT 1 FROM article_chunks_v2 c WHERE c.article_id=a.id)
                ORDER BY a.published_at DESC NULLS LAST, a.id DESC
                LIMIT %s
            """, (limit,))
            rows = cur.fetchall()

            print(f"V2 articles awaiting chunks: {len(rows)}; apply={apply}")
            for article_id, title, description, summary, explanation, importance in rows:
                try:
                    content = build_clean_article(title=title, description=description,
                        ai_summary=summary, beginner_explanation=explanation, why_it_matters=importance)
                    chunks = chunk_text(content)
                    if not chunks:
                        raise ValueError("No indexable content.")
                    inserted = len(chunks)
                    if apply:
                        if model is None:
                            model = get_embedding_model()
                        embeddings = model.encode([c["content"] for c in chunks],
                            batch_size=32, normalize_embeddings=True, show_progress_bar=False)
                        if len(embeddings) != len(chunks):
                            raise ValueError("Embedding count mismatch.")
                        inserted = 0
                        for chunk, embedding in zip(chunks, embeddings):
                            vector = [float(v) for v in embedding]
                            if (len(vector) != 384 or not all(math.isfinite(v) for v in vector)
                                    or not any(vector)):
                                raise ValueError("Invalid embedding vector.")
                            cur.execute("""
                                INSERT INTO article_chunks_v2
                                  (article_id, chunk_index, content, token_count, embedding)
                                VALUES (%s, %s, %s, %s, %s::vector)
                                ON CONFLICT (article_id,chunk_index) DO NOTHING
                            """, (article_id, chunk["chunk_index"], chunk["content"],
                                  chunk["token_count"], "[" + ",".join(map(str, vector)) + "]"))
                            inserted += cur.rowcount
                        # All chunks for one article are committed together.
                        conn.commit()
                    report["processed"] += 1
                    report["chunks"] += inserted
                except Exception as error:
                    if apply:
                        conn.rollback()
                    report["errors"] += 1
                    print(f"V2 indexing failed for article {article_id}: {type(error).__name__}")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args()
    result = update_chunk_index(apply=args.apply, limit=args.limit)
    print(result)
    raise SystemExit(1 if result["errors"] else 0)
