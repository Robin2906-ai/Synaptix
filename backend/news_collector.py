import argparse
from datetime import datetime
import os

import feedparser
import psycopg

from ai_analyzer import analyze_article
from openai_config import load_project_env


sources = {
    "Ars Technica": "https://feeds.arstechnica.com/arstechnica/index",
    "Hacker News": "https://hnrss.org/frontpage",
    "OpenAI": "https://openai.com/news/rss.xml",
    "Google AI": "https://blog.google/technology/ai/rss/",
}


def published_at(entry):
    """Extract publication timestamp from a parsed feed entry."""
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return None
    return datetime(*parsed[:6])


def article_values(entry, source_name):
    """Normalize a feed entry dictionary or return None if missing required fields."""
    title = (entry.get("title") or "").strip()
    url = (entry.get("link") or "").strip()
    if not title or not url:
        return None
    description = (
        entry.get("summary") or entry.get("description") or ""
    ).strip()
    return {
        "title": title,
        "description": description,
        "url": url,
        "source": source_name,
        "published_at": published_at(entry),
    }


def collect_news(limit=10):
    """Collect recent RSS stories, classify/analyze new ones, and store in PostgreSQL."""
    load_project_env()
    connection = psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"))
    cursor = connection.cursor()

    new_articles = 0
    existing_articles = 0
    old_articles = 0
    invalid_articles = 0
    non_tech_articles = 0
    ai_errors = 0

    try:
        for source_name, rss_url in sources.items():
            print("\n========================================")
            print(f"Collecting from: {source_name}")
            print("========================================")

            feed = feedparser.parse(rss_url)
            print(f"Found {len(feed.entries)} articles in RSS feed")
            print(f"Processing first {limit} articles")

            for entry in feed.entries[:limit]:
                values = article_values(entry, source_name)
                if values is None:
                    print("⚠️ Skipping invalid article")
                    invalid_articles += 1
                    continue

                cursor.execute(
                    """
                    SELECT 1
                    FROM articles
                    WHERE url = %s
                    LIMIT 1
                    """,
                    (values["url"],),
                )
                if cursor.fetchone():
                    print(f"⏭️ Already exists: {values['title'][:70]}")
                    existing_articles += 1
                    continue

                print(f"\n🤖 Analyzing: {values['title'][:70]}")
                try:
                    analysis = analyze_article(
                        values["title"],
                        values["description"],
                    )
                except Exception as error:
                    print(f"❌ AI error: {type(error).__name__}")
                    ai_errors += 1
                    continue

                is_tech = analysis.get("is_tech", False)
                if not is_tech:
                    print("🚫 Not technology — skipped")
                    non_tech_articles += 1
                    continue

                category = analysis.get("category", "")
                companies = analysis.get("companies", [])
                technologies = analysis.get("technologies", [])
                importance = analysis.get("importance", 1)
                summary = analysis.get("summary", "")
                beginner_explanation = analysis.get("beginner_explanation", "")
                why_it_matters = analysis.get("why_it_matters", "")

                cursor.execute(
                    """
                    INSERT INTO articles
                    (
                        title,
                        description,
                        url,
                        source,
                        published_at,
                        is_tech,
                        category,
                        companies,
                        technologies,
                        importance,
                        ai_summary,
                        beginner_explanation,
                        why_it_matters
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (url)
                    DO NOTHING
                    """,
                    (
                        values["title"],
                        values["description"],
                        values["url"],
                        values["source"],
                        values["published_at"],
                        is_tech,
                        category,
                        companies,
                        technologies,
                        importance,
                        summary,
                        beginner_explanation,
                        why_it_matters,
                    ),
                )

                if cursor.rowcount == 1:
                    new_articles += 1
                    print("✅ Technology article saved!")
                    print(f"   Category: {category}")
                    print(f"   Importance: {importance}/10")
                else:
                    existing_articles += 1

        connection.commit()
    finally:
        cursor.close()
        connection.close()

    print("\n============================================")
    print("          COLLECTION FINISHED")
    print("============================================")
    print(f"🆕 New tech articles added: {new_articles}")
    print(f"⏭️ Existing articles skipped: {existing_articles}")
    print(f"📅 Old articles skipped: {old_articles}")
    print(f"🚫 Non-tech articles skipped: {non_tech_articles}")
    print(f"⚠️ Invalid articles skipped: {invalid_articles}")
    print(f"❌ AI errors: {ai_errors}")
    print("============================================")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Collect recent tech news stories.")
    parser.add_argument("--limit", type=int, default=10, help="Items per RSS source.")
    args = parser.parse_args()
    collect_news(limit=args.limit)
