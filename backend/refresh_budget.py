"""A durable, conservative daily reservation for automated RSS AI analysis."""
import os

LOCK_ID = 726015244


def reserve_calls(maximum, daily_limit, *, connect=None, pace_minutes=None):
    if type(maximum) is not int or type(daily_limit) is not int or not 0 <= maximum <= 100 or not 1 <= daily_limit <= 1000:
        raise ValueError("Invalid refresh budget.")
    if pace_minutes is not None and (type(pace_minutes) is not int or not 5 <= pace_minutes <= 1440):
        raise ValueError("Invalid budget pacing interval.")
    if connect is None:
        import psycopg
        connect = lambda: psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"), connect_timeout=5)
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SET LOCAL lock_timeout = '5s'")
        cur.execute("SET LOCAL statement_timeout = '8s'")
        cur.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
        cur.execute("DELETE FROM synaptix_refresh_budget WHERE budget_day < (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date - 7")
        cur.execute("""
            INSERT INTO synaptix_refresh_budget (budget_day, reserved_calls)
            VALUES ((CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date, 0)
            ON CONFLICT (budget_day) DO NOTHING
        """)
        cur.execute("""
            SELECT reserved_calls FROM synaptix_refresh_budget
            WHERE budget_day = (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date
        """)
        reserved = cur.fetchone()[0]
        allowed = daily_limit
        if pace_minutes is not None:
            cur.execute("SELECT EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::time)")
            elapsed_minutes = float(cur.fetchone()[0]) / 60
            # Release the daily allocation gradually, with one initial slot.
            allowed = min(daily_limit, max(1, int(daily_limit * (elapsed_minutes + pace_minutes) / 1440)))
        granted = min(maximum, max(0, allowed - reserved))
        cur.execute("""
            UPDATE synaptix_refresh_budget SET reserved_calls = reserved_calls + %s
            WHERE budget_day = (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date
        """, (granted,))
    # Reserve before any paid invocation. Do not refund on
    # crash or ambiguous paid invocation, so restarts cannot overspend.
    return granted
