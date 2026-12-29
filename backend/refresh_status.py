"""Nonpersonal worker status and public-news freshness telemetry."""
import os


def connect():
    import psycopg
    return psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"), connect_timeout=5)


def mark_started(*, factory=connect):
    with factory() as conn, conn.cursor() as cur:
        cur.execute("""
            INSERT INTO synaptix_refresh_state (singleton, started_at, status)
            VALUES (TRUE, CURRENT_TIMESTAMP, 'running')
            ON CONFLICT (singleton) DO UPDATE SET started_at = EXCLUDED.started_at, status = 'running'
        """)


def mark_finished(status, *, factory=connect):
    if status not in {"ok", "degraded", "error"}:
        raise ValueError("Invalid refresh status.")
    with factory() as conn, conn.cursor() as cur:
        cur.execute("""
            UPDATE synaptix_refresh_state
            SET finished_at = CURRENT_TIMESTAMP, status = %s,
                last_success_at = CASE WHEN %s = 'ok' THEN CURRENT_TIMESTAMP ELSE last_success_at END
            WHERE singleton = TRUE
        """, (status, status))


def cycle_status(report):
    collection = report.get("collection") or {}
    legacy = report.get("legacy_index") or {}
    v2 = report.get("v2_index") or {}
    passages = report.get("passage_index") or {}
    return "degraded" if (collection.get("feed_errors", 0) or collection.get("ai_errors", 0)
                          or legacy.get("errors", 0) or v2.get("errors", 0) or passages.get("errors", 0)) else "ok"


def read_status(connection):
    connection.read_only = True
    with connection.cursor() as cur:
        cur.execute("SET LOCAL statement_timeout = '5s'")
        cur.execute("""
            SELECT MAX(published_at),
                   COUNT(*) FILTER (WHERE published_at >= (CURRENT_TIMESTAMP AT TIME ZONE 'UTC') - INTERVAL '1 day')
            FROM articles WHERE is_tech = TRUE
        """)
        latest, recent = cur.fetchone()
        cur.execute("SELECT to_regclass('synaptix_refresh_state')")
        exists = bool(cur.fetchone()[0])
        row = None
        if exists:
            cur.execute("SELECT status, started_at, finished_at, last_success_at FROM synaptix_refresh_state WHERE singleton = TRUE")
            row = cur.fetchone()
        from refresh_news import LOCK_ID
        # Observe the actual session lock rather than trusting a stale row after
        # a crash or graceful stop. A single bigint advisory lock uses objsubid=1.
        cur.execute("""
            SELECT EXISTS (SELECT 1 FROM pg_locks WHERE locktype = 'advisory'
                AND database = (SELECT oid FROM pg_database WHERE datname = current_database())
                AND classid = 0 AND objid = %s AND objsubid = 1 AND granted)
        """, (LOCK_ID,))
        active = bool(cur.fetchone()[0])
    status = row[0] if active and row else "running" if active else "not_started" if exists else "not_configured"
    return {"latest_published_at": latest, "indexed_last_24h": recent,
            "worker_status": status, "last_cycle_status": row[0] if row else None,
            "last_cycle_started_at": row[1] if row else None,
            "last_cycle_finished_at": row[2] if row else None,
            "last_successful_cycle_at": row[3] if row else None}
