"""Inspect or explicitly bootstrap a Synaptix database without replacing existing rows."""
import argparse
import os
from pathlib import Path

REQUIRED_COLUMNS = {
    "articles": {"id", "title", "description", "url", "source", "published_at",
                 "collected_at", "is_tech", "category", "companies", "technologies",
                 "importance", "ai_summary", "beginner_explanation", "why_it_matters"},
    "companies": {"id", "name", "created_at"},
    "article_companies": {"article_id", "company_id"},
    "article_embeddings": {"id", "article_id", "content", "embedding", "created_at"},
    "article_chunks": {"chunk_id", "article_id", "chunk_index", "content", "token_count", "embedding"},
    "article_chunks_v2": {"chunk_id", "article_id", "chunk_index", "content", "token_count", "embedding"},
}
VECTOR_TABLES = ("article_embeddings", "article_chunks", "article_chunks_v2")
SQL_PATH = Path(__file__).with_name("schema_bootstrap.sql")


def schema_status(connection):
    """Check required columns and vector dimensions; does not modify data."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT table_name, column_name FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = ANY(%s)
        """, (list(REQUIRED_COLUMNS),))
        observed = {table: set() for table in REQUIRED_COLUMNS}
        for table, column in cursor.fetchall():
            if table in observed:
                observed[table].add(column)
        missing = [f"{table}.{column}" for table, columns in REQUIRED_COLUMNS.items()
                   for column in sorted(columns - observed[table])]
        cursor.execute("""
            SELECT c.relname, pg_catalog.format_type(a.atttypid, a.atttypmod)
            FROM pg_catalog.pg_attribute a
            JOIN pg_catalog.pg_class c ON c.oid = a.attrelid
            JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relname = ANY(%s)
              AND a.attname = 'embedding' AND NOT a.attisdropped
        """, (list(VECTOR_TABLES),))
        vectors = dict(cursor.fetchall())
        invalid = [table for table in VECTOR_TABLES
                   if vectors.get(table) not in {"vector(384)", "public.vector(384)"}]
    return {"ready": not missing and not invalid, "missing_columns": missing,
            "invalid_vectors": invalid}


def setup_database(*, apply=False, check=False):
    if not apply and not check:
        return {"mode": "dry-run", "database_access": False}
    import psycopg
    from openai_config import load_project_env
    load_project_env()
    with psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"), connect_timeout=5) as conn:
        conn.read_only = not apply
        if apply:
            with conn.cursor() as cursor:
                cursor.execute("SET LOCAL lock_timeout = '10s'")
                cursor.execute("SELECT pg_advisory_xact_lock(%s)", (726015242,))
                cursor.execute(SQL_PATH.read_text(encoding="utf-8"))
        result = schema_status(conn)
        if apply and not result["ready"]:
            raise RuntimeError("Schema mismatch. No bootstrap changes committed.")
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check", action="store_true", help="Read-only schema verification")
    modes.add_argument("--apply", action="store_true", help="Explicit additive schema changes")
    args = parser.parse_args()
    try:
        result = setup_database(apply=args.apply, check=args.check)
        print(result)
        return 0 if result.get("ready", True) else 1
    except Exception as error:
        print(f"Database setup failed: {type(error).__name__}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
