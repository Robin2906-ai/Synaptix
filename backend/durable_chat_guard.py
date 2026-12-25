"""Opt-in PostgreSQL-backed invitation quotas, with no conversation or IP data.

Only random lease IDs, invitation digests (if applicable), timestamps and
expiry are retained. The rolling windows survive backend process restarts.
"""
import os
from uuid import uuid4

from chat_guard import ChatGate, GuardError

LOCK_ID = 726015243
LEASE_SECONDS = 1800


class DurableLease:
    def __init__(self, gate, lease_id):
        self._gate = gate
        self._id = lease_id
        self._released = False

    def release(self):
        if self._released:
            return
        try:
            with self._gate.connect() as conn, conn.cursor() as cur:
                cur.execute("SET LOCAL statement_timeout = '5s'")
                cur.execute("UPDATE synaptix_chat_leases SET active_until = NULL WHERE lease_id = %s", (self._id,))
            self._released = True
        except Exception as error:
            # Failed release is conservative: expiry eventually frees capacity.
            print(f"Chat lease release unavailable: {type(error).__name__}")


class PostgresChatGate(ChatGate):
    def __init__(self, policy, *, connect=None):
        super().__init__(policy)
        self._connect = connect

    def connect(self):
        if self._connect is not None:
            return self._connect()
        import psycopg
        return psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"), connect_timeout=5)

    def ready(self):
        with self.connect() as conn:
            conn.read_only = True
            with conn.cursor() as cur:
                # Check that all required columns exist, not merely the table name.
                cur.execute("SELECT lease_id, invite_digest, created_at, active_until FROM synaptix_chat_leases LIMIT 0")
        return True

    @staticmethod
    def _check(counts, minute, day, concurrent):
        per_minute, per_day, active = counts
        if per_day >= day:
            raise GuardError(429, "Daily chat limit reached. Try again later.", 86400)
        if per_minute >= minute:
            raise GuardError(429, "Chat rate limit reached. Try again shortly.", 60)
        if active >= concurrent:
            raise GuardError(429, "Synaptix is busy. Try again shortly.", 3)

    @staticmethod
    def _counts(cur, invite=None):
        sql = """
            SELECT COUNT(*) FILTER (WHERE created_at > CURRENT_TIMESTAMP - INTERVAL '1 minute'),
                   COUNT(*) FILTER (WHERE created_at > CURRENT_TIMESTAMP - INTERVAL '1 day'),
                   COUNT(*) FILTER (WHERE active_until > CURRENT_TIMESTAMP)
            FROM synaptix_chat_leases
        """
        if invite is None:
            cur.execute(sql)
        else:
            cur.execute(sql + " WHERE invite_digest = %s", (invite,))
        return cur.fetchone()

    def acquire(self, authorization=None, *, newly_issued=False):
        invite = self._authorize(authorization)
        lease_id = uuid4()
        p = self.policy
        try:
            with self.connect() as conn, conn.cursor() as cur:
                cur.execute("SET LOCAL lock_timeout = '5s'")
                cur.execute("SET LOCAL statement_timeout = '8s'")
                # Serialize admissions across all processes sharing this database.
                cur.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
                cur.execute("DELETE FROM synaptix_chat_leases WHERE created_at <= CURRENT_TIMESTAMP - INTERVAL '1 day' AND (active_until IS NULL OR active_until <= CURRENT_TIMESTAMP)")
                self._check(self._counts(cur), p.per_minute, p.per_day, p.concurrent)
                if invite is not None:
                    self._check(self._counts(cur, invite), p.invite_per_minute, p.invite_per_day, p.invite_concurrent)
                if p.public_session_key and newly_issued:
                    # No separate account table: first successful admission for
                    # a cookie counts as one anonymous pass in the same rolling window.
                    cur.execute("""
                        SELECT COUNT(DISTINCT invite_digest) FROM synaptix_chat_leases
                        WHERE created_at > CURRENT_TIMESTAMP - INTERVAL '1 day'
                    """)
                    if cur.fetchone()[0] >= p.free_passes_per_day:
                        raise GuardError(429, "Free access is full. Try again later.", 86400)
                cur.execute("""
                    INSERT INTO synaptix_chat_leases (lease_id, invite_digest, created_at, active_until)
                    VALUES (%s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP + %s * INTERVAL '1 second')
                """, (lease_id, invite, LEASE_SECONDS))
            return DurableLease(self, lease_id)
        except GuardError:
            raise
        except Exception as error:
            print(f"Chat quota storage unavailable: {type(error).__name__}")
            # Never fall back to process-local accounting when durable quota fails.
            raise GuardError(503, "Chat access is temporarily unavailable.") from None


def purge_expired(connect):
    """Prune quota metadata when an operator runs maintenance, even when idle."""
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SET LOCAL statement_timeout = '8s'")
        cur.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
        cur.execute("DELETE FROM synaptix_chat_leases WHERE created_at <= CURRENT_TIMESTAMP - INTERVAL '1 day' AND (active_until IS NULL OR active_until <= CURRENT_TIMESTAMP)")
        return cur.rowcount
