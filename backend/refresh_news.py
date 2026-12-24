"""Budgeted, explicit news collection and indexing worker.

Default mode prints the plan; no RSS, DB, model or paid API calls.
An operator must use --apply to allow collection, API calls and inserts.
"""
import argparse
import os
import time
from contextlib import contextmanager

LOCK_ID = 726015241


@contextmanager
def worker_lock():
    """Only one refresh worker per database; release session lock on close."""
    import psycopg
    from openai_config import load_project_env
    load_project_env()
    with psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"), autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_try_advisory_lock(%s)", (LOCK_ID,))
            if not cur.fetchone()[0]:
                raise RuntimeError("Another refresh worker already holds the lock.")
            try:
                cur.execute("SELECT to_regclass('article_chunks_v2')")
                if not cur.fetchone()[0]:
                    raise RuntimeError("V2 chunk index missing. No collection started.")
                yield
            finally:
                cur.execute("SELECT pg_advisory_unlock(%s)", (LOCK_ID,))


def run_cycle(*, feed_limit, max_ai_calls, max_age_hours, collector=None,
              legacy_index=None, v2_index=None, cache_rejections=False, source_offset=0, reserve_analysis=None):
    if collector is None:
        from news_collector import collect_news
        collector = collect_news
    if legacy_index is None:
        from generate_embeddings import generate_embeddings
        legacy_index = generate_embeddings
    if v2_index is None:
        from update_chunk_index import update_chunk_index
        v2_index = update_chunk_index
    options = {"limit": feed_limit, "max_ai_calls": max_ai_calls, "max_age_hours": max_age_hours}
    if cache_rejections:
        options["cache_rejections"] = True
        options["source_offset"] = source_offset
    if reserve_analysis is not None:
        options["reserve_analysis"] = reserve_analysis
    collection = collector(**options)
    legacy = legacy_index()
    v2 = v2_index(apply=True, limit=100)
    return {"collection": collection, "legacy_index": legacy, "v2_index": v2}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--feed-limit", type=int, default=10, choices=range(1, 101))
    parser.add_argument("--max-ai-calls", type=int, default=8, choices=range(0, 101))
    parser.add_argument("--max-age-hours", type=int, default=72, choices=range(1, 721))
    parser.add_argument("--continuous", action="store_true", help="Run repeatedly with a durable daily reservation")
    parser.add_argument("--daily-ai-budget", type=int, default=24, choices=range(1, 1001))
    parser.add_argument("--cycles", type=int, default=1, choices=range(1, 49))
    parser.add_argument("--interval-minutes", type=int, default=30, choices=range(5, 1441))
    args = parser.parse_args()
    if args.continuous:
        print(f"Apply={args.apply}; continuous worker: daily reservation cap={args.daily_ai_budget}; interval={args.interval_minutes} min")
    else:
        print(f"Apply={args.apply}; cycles={args.cycles}; "
              f"max analysis invocations={args.cycles * args.max_ai_calls}; "
              f"interval={args.interval_minutes} min")
    if not args.apply:
        print("Dry run: no network requests, model downloads, database writes or paid calls.")
        return

    if args.continuous:
        from openai_config import load_project_env
        from refresh_budget import reserve_calls
        from refresh_status import mark_started, mark_finished, cycle_status
        from durable_chat_guard import PostgresChatGate, purge_expired
        from chat_guard import ChatPolicy
        load_project_env()
        if os.getenv("SYNAPTIX_ENABLE_AUTO_REFRESH") != "1" or not os.getenv("OPENAI_API_KEY"):
            raise RuntimeError("Continuous refresh requires explicit enablement and a configured provider key.")
        with worker_lock():
            cycle_index = int(time.time() // (args.interval_minutes * 60))
            while True:
                try:
                    mark_started()
                    # Only operational quota metadata, no user questions.
                    purge_expired(PostgresChatGate(ChatPolicy()).connect)
                    report = run_cycle(feed_limit=args.feed_limit, max_ai_calls=args.max_ai_calls,
                                       max_age_hours=args.max_age_hours,
                                       cache_rejections=True, source_offset=cycle_index,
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
    with worker_lock():
        for i in range(args.cycles):
            report = run_cycle(feed_limit=args.feed_limit, max_ai_calls=args.max_ai_calls,
                               max_age_hours=args.max_age_hours)
            print(f"Cycle {i + 1} report:", report)
            if i + 1 < args.cycles:
                time.sleep(args.interval_minutes * 60)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Refresh stopped.")
    except Exception as error:
        print(f"Refresh failed: {type(error).__name__}")
        raise SystemExit(1)
