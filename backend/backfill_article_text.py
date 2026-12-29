"""Save the full text of stories collected before text was stored. Reads publishers only; no AI calls."""
import argparse
import os
import time

from article_images import publisher_for
from news_collector import FEED_ONLY
from publisher_text import publisher_context
from story_checks import MIN_PAGE_WORDS, word_count


def backfill(*, apply=False, limit=50, delay=1.0):
    import psycopg
    from openai_config import load_project_env
    load_project_env()
    with psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"), connect_timeout=5, autocommit=True) as conn:
        rows = conn.execute("""
            SELECT a.id, a.url FROM articles a
            LEFT JOIN article_texts t ON t.article_id = a.id
            WHERE a.is_tech = TRUE AND t.article_id IS NULL
            ORDER BY a.published_at DESC NULLS LAST, a.id DESC
        """).fetchall()
        readable = [row for row in rows if publisher_for(row[1]) not in (None, *FEED_ONLY)]
        report = {"without_text": len(rows), "readable": len(readable), "saved": 0, "unavailable": 0}
        if not apply:
            return report
        policies = {}
        for article_id, url in readable[:limit]:
            try:
                text, _ = publisher_context(url, policies)
            except Exception as error:
                print(f"Story {article_id}: {type(error).__name__}")
                text = ""
            if word_count(text) < MIN_PAGE_WORDS:
                report["unavailable"] += 1
            else:
                conn.execute("""
                    INSERT INTO article_texts (article_id, content, word_count, origin)
                    VALUES (%s, %s, %s, 'page') ON CONFLICT (article_id) DO NOTHING
                """, (article_id, text, word_count(text)))
                report["saved"] += 1
            time.sleep(delay)
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Fetch and save. Without it, only count.")
    parser.add_argument("--limit", type=int, default=50, choices=range(1, 1001), metavar="1-1000")
    options = parser.parse_args()
    print(backfill(apply=options.apply, limit=options.limit))
