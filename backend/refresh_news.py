"""Budgeted, explicit news collection and indexing worker.

Default mode prints the plan; no RSS, DB, model or paid API calls.
An operator must use --apply to allow collection, API calls and inserts.
"""
import argparse
import json
import os
import time
from contextlib import contextmanager

LOCK_ID = 726015241


class RefreshPreflightError(RuntimeError):
    """Only fixed, non-sensitive operator-facing messages."""


@contextmanager
def worker_lock():
    """Only one refresh worker per database; release session lock on close."""
    import psycopg
    from openai_config import load_project_env
    load_project_env()
    with psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"), autocommit=True, connect_timeout=5) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_try_advisory_lock(%s)", (LOCK_ID,))
            if not cur.fetchone()[0]:
                raise RefreshPreflightError("Another refresh worker is already running. Stop it before starting a new one.")
            try:
                cur.execute("SELECT to_regclass('article_chunks_v2')")
                if not cur.fetchone()[0]:
                    raise RefreshPreflightError("V2 chunk index missing. Review database setup before collection.")
                yield conn
            finally:
                cur.execute("SELECT pg_advisory_unlock(%s)", (LOCK_ID,))


def verify_lock_connection(connection):
    # A dropped session loses its advisory lock. Never start a subsequent
    # cycle on a disconnected session (Compose may restart the worker).
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
        cur.fetchone()


def diagnostic(*, probe_feeds=False):
    """Read-only operational checks. RSS requests require separate opt-in."""
    from openai_config import load_project_env, get_openai_model
    from db_setup import setup_database
    load_project_env()
    result = {"provider_key_configured": bool(os.getenv("OPENAI_API_KEY", "").strip()),
              "model": get_openai_model(),
              "automatic_refresh_enabled": os.getenv("SYNAPTIX_ENABLE_AUTO_REFRESH") == "1"}
    try:
        result["database"] = setup_database(check=True, operational=True)
    except Exception as error:
        result["database"] = {"ready": False, "error_type": type(error).__name__}
    result["continuous_prerequisites_met"] = bool(result["database"]["ready"] and
        result["provider_key_configured"] and result["automatic_refresh_enabled"])
    if probe_feeds:
        from news_collector import fetch_feed, sources, article_values
        from datetime import datetime, timedelta, timezone
        cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=72)
        reports = []
        for name, url in sources.items():
            try:
                entries = fetch_feed(url).entries
                values = [article_values(entry, name) for entry in entries[:100]]
                now = datetime.now(timezone.utc).replace(tzinfo=None)
                fresh = sum(1 for v in values if v and v["published_at"] and cutoff <= v["published_at"] <= now + timedelta(hours=2))
                reports.append({"source": name, "status": "ok", "entries": len(entries), "recent_valid_entries_first_100": fresh})
            except Exception as error:
                reports.append({"source": name, "status": "unavailable", "error_type": type(error).__name__})
        result["feeds"] = reports
    return result


def preflight(*, continuous, max_ai_calls):
    from openai_config import load_project_env
    from db_setup import setup_database
    load_project_env()
    if continuous and os.getenv("SYNAPTIX_ENABLE_AUTO_REFRESH") != "1":
        raise RefreshPreflightError("Set SYNAPTIX_ENABLE_AUTO_REFRESH=1 to explicitly enable continuous collection.")
    if (continuous or max_ai_calls) and not os.getenv("OPENAI_API_KEY", "").strip():
        raise RefreshPreflightError("OpenAI key missing from the private environment.")
    status = setup_database(check=True, operational=continuous)
    if not status["ready"]:
        print(json.dumps(status))  # only public schema identifiers, never DSN or secrets
        raise RefreshPreflightError("Database schema incomplete. Run the read-only check, review and back up the target database before bootstrap.")


def run_cycle(*, feed_limit, max_ai_calls, max_age_hours, collector=None,
              legacy_index=None, v2_index=None, passage_index=None, cache_rejections=False, source_offset=0, reserve_analysis=None):
    if collector is None:
        from news_collector import collect_news
        collector = collect_news
    if legacy_index is None:
        from generate_embeddings import generate_embeddings
        legacy_index = generate_embeddings
    if v2_index is None:
        from update_chunk_index import update_chunk_index
        v2_index = update_chunk_index
    if passage_index is None:
        from article_passages import index_passages
        passage_index = index_passages
    options = {"limit": feed_limit, "max_ai_calls": max_ai_calls, "max_age_hours": max_age_hours}
    if cache_rejections:
        options["cache_rejections"] = True
        options["source_offset"] = source_offset
    if reserve_analysis is not None:
        options["reserve_analysis"] = reserve_analysis
    collection = collector(**options)
    legacy = legacy_index()
    v2 = v2_index(apply=True, limit=100)
    passages = passage_index(apply=True, limit=100)
    return {"collection": collection, "legacy_index": legacy, "v2_index": v2, "passage_index": passages}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--check", action="store_true", help="Read-only checks; never call the LLM")
    parser.add_argument("--probe-feeds", action="store_true", help="With --check, also fetch RSS to report aggregate counts")
    parser.add_argument("--feed-limit", type=int, default=10, choices=range(1, 101))
    parser.add_argument("--max-ai-calls", type=int, default=8, choices=range(0, 101))
    parser.add_argument("--max-age-hours", type=int, default=72, choices=range(1, 721))
    parser.add_argument("--continuous", action="store_true", help="Run repeatedly with a durable daily reservation")
    parser.add_argument("--daily-ai-budget", type=int, default=24, choices=range(1, 1001))
    parser.add_argument("--cycles", type=int, default=1, choices=range(1, 49))
    parser.add_argument("--interval-minutes", type=int, default=30, choices=range(5, 1441))
    args = parser.parse_args()
    if args.probe_feeds and not args.check:
        parser.error("--probe-feeds requires --check")
    if args.check:
        result = diagnostic(probe_feeds=args.probe_feeds)
        print(json.dumps(result, indent=2))
        return
    if args.continuous:
        print(f"Apply={args.apply}; continuous worker: daily reservation cap={args.daily_ai_budget}; interval={args.interval_minutes} min")
    else:
        print(f"Apply={args.apply}; cycles={args.cycles}; "
              f"max analysis invocations={args.cycles * args.max_ai_calls}; "
              f"interval={args.interval_minutes} min")
    if not args.apply:
        print("Dry run: no network requests, model downloads, database writes or paid calls.")
        return

    preflight(continuous=args.continuous, max_ai_calls=args.max_ai_calls)
    if args.continuous:
        from refresh_budget import reserve_calls
        from refresh_status import mark_started, mark_finished, cycle_status
        from durable_chat_guard import PostgresChatGate, purge_expired
        from chat_guard import ChatPolicy
        with worker_lock() as lock_connection:
            cycle_index = int(time.time() // (args.interval_minutes * 60))
            while True:
                verify_lock_connection(lock_connection)
                try:
                    mark_started()
                    # Only operational quota metadata, no user questions.
                    purge_expired(PostgresChatGate(ChatPolicy()).connect)
                    report = run_cycle(feed_limit=args.feed_limit, max_ai_calls=args.max_ai_calls,
                                       max_age_hours=args.max_age_hours,
                                       cache_rejections=True, source_offset=cycle_index * args.max_ai_calls,
                                       reserve_analysis=lambda: reserve_calls(
                                           1, args.daily_ai_budget, pace_minutes=args.interval_minutes
                                       ) == 1)
                    mark_finished(cycle_status(report))
                    print("Scheduled refresh report:", report)
                except Exception as error:
                    print(f"Scheduled refresh failed: {type(error).__name__}")
                    try:
                        mark_finished("error")
                    except Exception as status_error:
                        print(f"Refresh status unavailable: {type(status_error).__name__}")
                cycle_index += 1
                time.sleep(args.interval_minutes * 60)
        return
    from refresh_status import mark_started, mark_finished, cycle_status
    with worker_lock() as lock_connection:
        with lock_connection.cursor() as cur:
            cur.execute("SELECT to_regclass('synaptix_refresh_state'), to_regclass('synaptix_news_skip')")
            status_available, skip_available = map(bool, cur.fetchone())
        for i in range(args.cycles):
            verify_lock_connection(lock_connection)
            if status_available:
                try:
                    mark_started()
                except Exception as error:
                    print(f"Refresh status unavailable: {type(error).__name__}")
                    status_available = False
            try:
                report = run_cycle(feed_limit=args.feed_limit, max_ai_calls=args.max_ai_calls,
                                   max_age_hours=args.max_age_hours,
                                   # Never pay twice for a story already turned down.
                                   cache_rejections=skip_available)
            except BaseException:
                if status_available:
                    try:
                        mark_finished("error")
                    except Exception as error:
                        print(f"Refresh status unavailable: {type(error).__name__}")
                raise
            if status_available:
                try:
                    mark_finished(cycle_status(report))
                except Exception as error:
                    print(f"Refresh status unavailable: {type(error).__name__}")
            print(f"Cycle {i + 1} report:", report)
            if i + 1 < args.cycles:
                time.sleep(args.interval_minutes * 60)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Refresh stopped.")
    except RefreshPreflightError as error:
        print(str(error))
        raise SystemExit(1)
    except Exception as error:
        print(f"Refresh failed: {type(error).__name__}")
        raise SystemExit(1)
