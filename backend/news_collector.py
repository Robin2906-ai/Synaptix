import argparse
import hashlib
import html
import re
from itertools import zip_longest
from datetime import datetime, timedelta, timezone
import os

import feedparser
import psycopg

from urllib.parse import urlparse
from urllib.request import Request, urlopen

from ai_analyzer import analyze_article, validate_analysis
from article_images import image_from_entry, publisher_for
from publisher_text import publisher_context
from openai_config import load_project_env


sources = {
    "Ars Technica": "https://feeds.arstechnica.com/arstechnica/index",
    "Hacker News": "https://hnrss.org/frontpage",
    "OpenAI": "https://openai.com/news/rss.xml",
    "Google AI": "https://blog.google/technology/ai/rss/",
    "TechCrunch": "https://techcrunch.com/feed/",
    "Krebs on Security": "https://krebsonsecurity.com/feed/",
    "IEEE Spectrum": "https://spectrum.ieee.org/feeds/feed.rss",
    "Semiconductor Engineering": "https://semiengineering.com/feed/",
    "NASA": "https://www.nasa.gov/news-release/feed/",
}


# Publisher pages read per cycle. Other stories fall back to the feed text.
MAX_PAGE_LOOKUPS = 8


def has_story_text(description):
    """False when a feed item carries only links and scores, as Hacker News items do."""
    text = re.sub(r"<[^>]+>", " ", description or "")
    text = re.sub(r"(?:Article URL|Comments URL):\s*\S+|(?:Points|# Comments):\s*\d+", " ", html.unescape(text))
    return bool(re.search(r"\w", text))


def interleaved(feeds):
    """One item from each source in turn, so a busy feed cannot use the whole budget."""
    for row in zip_longest(*([(name, url, entry) for entry in entries] for name, url, entries in feeds)):
        yield from (item for item in row if item is not None)


def published_at(entry):
    """Extract publication timestamp from a parsed feed entry."""
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return None
    try:
        return datetime(*parsed[:6])
    except (TypeError, ValueError, OverflowError):
        return None


def headline_values(entry, source_name):
    """Normalize a feed entry dictionary or return None if missing required fields."""
    title = entry.get("title") or ""
    url = entry.get("link") or ""
    if not isinstance(title, str) or not isinstance(url, str):
        return None
    title, url = title.strip(), url.strip()
    try:
        parsed = urlparse(url)
        valid = parsed.scheme in {"http", "https"} and bool(parsed.hostname) and not parsed.username and not parsed.password
    except ValueError:
        return None
    if not title or not valid or len(url) > 4000:
        return None
    title = title.replace("\x00", "")[:500].strip()
    if not title or "\x00" in url:
        return None
    return {
        "title": title,
        "url": url,
        "source": source_name,
        "published_at": published_at(entry),
    }


def article_values(entry, source_name):
    values = headline_values(entry, source_name)
    if not values:
        return None
    description = entry.get("summary") or entry.get("description") or ""
    if not isinstance(description, str):
        description = ""
    values["description"] = description.replace("\x00", "")[:12000].strip()
    values["image_url"] = image_from_entry(entry, values["url"])
    return values


def fetch_feed(url):
    # The source list is fixed; cap response size and request time.
    request = Request(url, headers={"User-Agent": "Synaptix RSS reader/1.0"})
    with urlopen(request, timeout=15) as response:
        payload = response.read(4 * 1024 * 1024 + 1)
    if len(payload) > 4 * 1024 * 1024:
        raise ValueError("Feed exceeds size limit")
    feed = feedparser.parse(payload)
    if not feed.entries and (getattr(feed, "bozo", False) or not getattr(feed, "version", "")):
        raise ValueError("Invalid RSS response")
    return feed


def collect_news(limit=10, *, max_ai_calls=None, max_age_hours=None, cache_rejections=False, source_offset=0, reserve_analysis=None):
    """Collect recent RSS stories, classify/analyze new ones, and store in PostgreSQL."""
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Feed limit must be between 1 and 100.")
    if max_ai_calls is not None and (type(max_ai_calls) is not int or max_ai_calls < 0):
        raise ValueError("Invalid analysis call budget.")
    if max_age_hours is not None and (type(max_age_hours) is not int or max_age_hours <= 0):
        raise ValueError("Invalid age limit.")
    if type(source_offset) is not int or source_offset < 0:
        raise ValueError("Invalid source offset.")
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    cutoff = now - timedelta(hours=max_age_hours) if max_age_hours else None
    future_limit = now + timedelta(hours=2)
    load_project_env()
    connection = psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"), connect_timeout=5, autocommit=True)
    cursor = connection.cursor()

    new_articles = 0
    existing_articles = 0
    old_articles = 0
    invalid_articles = 0
    non_tech_articles = 0
    ai_errors = 0
    ai_calls = 0
    feed_errors = 0
    budget_skipped = 0
    cached_rejections = 0
    budget_exhausted = False
    seen_urls = set()
    image_column_available = True
    page_lookups = 0
    policies = {}
    origins_available = None

    def save_image(values):
        nonlocal image_column_available
        if not image_column_available:
            return
        image = values.get("image_url")
        if image:
            try:
                cursor.execute("UPDATE articles SET image_url = %s WHERE url = %s AND image_url IS NULL", (image, values["url"]))
            except psycopg.errors.UndefinedColumn:
                image_column_available = False
                print("Optional image_url column missing. Run backfill_article_images.py --apply.")

    try:
        ordered_sources = list(sources.items())
        if ordered_sources:
            offset = source_offset % len(ordered_sources)
            ordered_sources = ordered_sources[offset:] + ordered_sources[:offset]
        if cache_rejections:
            cursor.execute("DELETE FROM synaptix_news_skip WHERE expires_at <= CURRENT_TIMESTAMP")
        feeds = []
        for source_name, rss_url in ordered_sources:
            try:
                feed = fetch_feed(rss_url)
            except Exception as error:
                feed_errors += 1
                print(f"{source_name}: feed unavailable: {type(error).__name__}")
                continue
            print(f"{source_name}: {len(feed.entries)} entries, checking up to {limit}")
            feeds.append((source_name, rss_url, feed.entries[:limit]))

        for source_name, rss_url, entry in interleaved(feeds):
            values = article_values(entry, source_name)
            if values is None:
                print("⚠️ Skipping invalid article")
                invalid_articles += 1
                continue

            if values["published_at"] is not None and values["published_at"] > future_limit:
                invalid_articles += 1
                continue
            if cutoff is not None and (
                values["published_at"] is None or values["published_at"] < cutoff
            ):
                old_articles += 1
                continue
            if values["url"] in seen_urls:
                existing_articles += 1
                continue
            seen_urls.add(values["url"])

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
                save_image(values)
                continue

            fingerprint = None
            if cache_rejections:
                fingerprint = hashlib.sha256(values["url"].encode("utf-8")).hexdigest()
                cursor.execute("SELECT 1 FROM synaptix_news_skip WHERE url_hash = %s AND expires_at > CURRENT_TIMESTAMP", (fingerprint,))
                if cursor.fetchone():
                    cached_rejections += 1
                    continue

            if budget_exhausted or (max_ai_calls is not None and ai_calls >= max_ai_calls):
                budget_skipped += 1
                continue
            if reserve_analysis is not None and not reserve_analysis():
                budget_exhausted = True
                budget_skipped += 1
                continue
            page_text = ""
            if page_lookups < MAX_PAGE_LOOKUPS and publisher_for(values["url"]):
                page_lookups += 1
                try:
                    page_text, image = publisher_context(values["url"], policies)
                    values["image_url"] = values["image_url"] or image
                except Exception as error:
                    print(f"Publisher text unavailable: {type(error).__name__}")
            description = values["description"] if has_story_text(values["description"]) else ""
            origin = "page" if page_text else ("feed" if description else "title")
            ai_calls += 1
            print(f"\n🤖 Analyzing: {values['title'][:70]}")
            try:
                analysis = analyze_article(
                    values["title"],
                    page_text or description[:6000],
                )
                analysis = validate_analysis(analysis)
            except Exception as error:
                print(f"❌ AI error: {type(error).__name__}")
                ai_errors += 1
                continue

            is_tech = analysis.get("is_tech", False)
            if not is_tech:
                print("🚫 Not technology — skipped")
                non_tech_articles += 1
                if cache_rejections:
                    cursor.execute("""
                        INSERT INTO synaptix_news_skip (url_hash, expires_at)
                        VALUES (%s, CURRENT_TIMESTAMP + INTERVAL '7 days')
                        ON CONFLICT (url_hash) DO UPDATE SET expires_at = EXCLUDED.expires_at
                    """, (fingerprint,))
                continue

            category = analysis.get("category", "")
            companies = analysis.get("companies", [])
            technologies = analysis.get("technologies", [])
            importance = analysis.get("importance", 1)
            summary = analysis.get("summary", "")
            beginner_explanation = analysis.get("beginner_explanation", "")
            why_it_matters = analysis.get("why_it_matters", "")

            if origins_available is None:
                cursor.execute("SELECT to_regclass('public.article_origins') IS NOT NULL")
                row = cursor.fetchone()
                origins_available = bool(row and row[0] is True)

            # One atomic statement, including provenance when bootstrapped.
            insert = """
                INSERT INTO articles (
                    title, url, source, published_at, is_tech, category,
                    companies, technologies, importance, ai_summary,
                    beginner_explanation, why_it_matters
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (url) DO NOTHING
            """
            params = (values["title"], values["url"], values["source"],
                      values["published_at"], is_tech, category, companies,
                      technologies, importance, summary, beginner_explanation, why_it_matters)
            if origins_available:
                insert = "WITH added AS (" + insert + """ RETURNING id, url)
                    INSERT INTO public.article_origins
                        (article_id, publisher_url, feed_url, analysis_input)
                    SELECT id, url, %s, %s FROM added"""
                params += (rss_url, origin)
            cursor.execute(insert, params)

            if cursor.rowcount == 1:
                new_articles += 1
                print("✅ Technology article saved!")
                print(f"   Category: {category}")
                print(f"   Importance: {importance}/10")
                save_image(values)
            else:
                existing_articles += 1

        # Each successful insert is already durable in autocommit mode.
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
    print(f"Feed errors: {feed_errors}")
    print(f"Analysis calls attempted: {ai_calls}")
    print(f"Deferred by budget: {budget_skipped}")
    print(f"Cached non-technology stories skipped: {cached_rejections}")
    print("============================================")
    return {"new_articles": new_articles, "existing_articles": existing_articles,
            "old_articles": old_articles, "invalid_articles": invalid_articles,
            "non_tech_articles": non_tech_articles, "ai_errors": ai_errors,
            "feed_errors": feed_errors, "ai_calls": ai_calls,
            "budget_skipped": budget_skipped, "cached_rejections": cached_rejections}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Collect recent tech news stories.")
    parser.add_argument("--limit", type=int, default=10, help="Items per RSS source.")
    parser.add_argument("--max-ai-calls", type=int, default=None)
    parser.add_argument("--max-age-hours", type=int, default=None)
    args = parser.parse_args()
    collect_news(limit=args.limit, max_ai_calls=args.max_ai_calls, max_age_hours=args.max_age_hours)
