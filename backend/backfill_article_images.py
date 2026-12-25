"""Add publisher image metadata to existing indexed articles; no AI calls."""
import argparse
import os
from article_images import fetch_publisher_image, image_from_html, publisher_for, PUBLISHERS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Add a nullable image column and enrich existing rows")
    parser.add_argument("--limit", type=int, default=40, help="Maximum indexed stories to inspect (1–100)")
    args = parser.parse_args()
    if not 1 <= args.limit <= 100:
        parser.error("--limit must be between 1 and 100")
    if not args.apply:
        print("Dry run: no DB or network access. Add --apply to enrich existing articles using publisher metadata only.")
        return
    import psycopg
    from openai_config import load_project_env
    load_project_env()
    with psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"), connect_timeout=5, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SET lock_timeout = '5s'")
            cur.execute("ALTER TABLE articles ADD COLUMN IF NOT EXISTS image_url TEXT")
            prefixes = [f"https://{host}/%" for hosts in PUBLISHERS.values() for host in hosts]
            cur.execute("""SELECT id, url, description FROM articles WHERE is_tech = TRUE AND image_url IS NULL
                AND url LIKE ANY(%s) ORDER BY published_at DESC NULLS LAST LIMIT %s""", (prefixes, args.limit))
            candidates = cur.fetchall()
        updated = 0
        for article_id, url, description in candidates:
            if not publisher_for(url):
                continue
            image = image_from_html(description, url)
            if not image:
                try:
                    image = fetch_publisher_image(url)
                except (OSError, ValueError):
                    # No guessing and no alternative unrelated photo.
                    continue
            if image:
                with conn.cursor() as cur:
                    cur.execute("UPDATE articles SET image_url = %s WHERE id = %s AND image_url IS NULL", (image, article_id))
                    updated += cur.rowcount
        print(f"Publisher image metadata added: {updated}/{len(candidates)}. No AI calls or image downloads.")


if __name__ == "__main__":
    main()
