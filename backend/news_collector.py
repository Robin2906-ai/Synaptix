import argparse
import hashlib
import html
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import zip_longest
from datetime import datetime, timedelta, timezone
import os

import feedparser
import psycopg

from urllib.parse import urlparse
from urllib.request import Request, urlopen

from ai_analyzer import analyze_article, validate_analysis
from article_images import image_from_entry, publisher_for
from publisher_text import article_text, publisher_context, read_body
from story_checks import MIN_FALLBACK_WORDS, MIN_PAGE_WORDS, StoryIndex, clean_url, is_promotion, word_count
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
    "Engadget": "https://www.engadget.com/rss.xml",
    "MIT Technology Review": "https://www.technologyreview.com/feed/",
    "Tom's Hardware": "https://www.tomshardware.com/feeds.xml",
    "ServeTheHome": "https://www.servethehome.com/feed/",
    "The Robot Report": "https://www.therobotreport.com/feed/",
    "Quanta Magazine": "https://www.quantamagazine.org/feed/",
    "MIT News": "https://news.mit.edu/rss/topic/artificial-intelligence2",
    "Google DeepMind": "https://deepmind.google/blog/rss.xml",
    "Google Research": "https://research.google/blog/rss/",
    "Hugging Face": "https://huggingface.co/blog/feed.xml",
    "Microsoft": "https://blogs.microsoft.com/feed/",
    "Microsoft Research": "https://www.microsoft.com/en-us/research/feed/",
    "Meta Engineering": "https://engineering.fb.com/feed/",
    "AWS Machine Learning": "https://aws.amazon.com/blogs/machine-learning/feed/",
    "Cloudflare": "https://blog.cloudflare.com/rss/",
    "NVIDIA": "https://blogs.nvidia.com/feed/",
    "Apple": "https://www.apple.com/newsroom/rss-feed.rss",
    "Stack Overflow": "https://stackoverflow.blog/feed/",
    "MacRumors": "https://feeds.macrumors.com/MacRumors-All",
    "New Atlas": "https://newatlas.com/index.rss",
    "InfoQ": "https://feed.infoq.com/",
    "The Hacker News": "https://feeds.feedburner.com/TheHackersNews",
    "SecurityWeek": "https://www.securityweek.com/feed/",
    "EFF": "https://www.eff.org/rss/updates.xml",
    "Space.com": "https://www.space.com/feeds.xml",
    "CleanTechnica": "https://cleantechnica.com/feed/",
    "GitHub Blog": "https://github.blog/feed/",
    "Google": "https://blog.google/rss/",
    "Google Cloud": "https://cloudblog.withgoogle.com/rss/",
    "Android Developers": "https://android-developers.googleblog.com/feeds/posts/default?alt=rss",
    "Apple Developer": "https://developer.apple.com/news/rss/news.rss",
    "Apple Machine Learning": "https://machinelearning.apple.com/rss.xml",
    "WebKit": "https://webkit.org/feed/atom/",
    "Windows": "https://blogs.windows.com/feed/",
    "Microsoft Security": "https://www.microsoft.com/en-us/security/blog/feed/",
    "PlayStation": "https://blog.playstation.com/feed/",
    "Meta": "https://about.fb.com/news/feed/",
    "TechRadar": "https://www.techradar.com/rss",
    "AppleInsider": "https://appleinsider.com/rss/news/",
    "SlashGear": "https://www.slashgear.com/feed/",
    "TechSpot": "https://www.techspot.com/backend.xml",
    "Hackaday": "https://hackaday.com/feed/",
    "Tech.eu": "https://tech.eu/feed/",
    "The Next Web": "https://thenextweb.com/feed",
    "Universe Today": "https://www.universetoday.com/feed",
    "MarkTechPost": "https://www.marktechpost.com/feed/",
    "Help Net Security": "https://www.helpnetsecurity.com/feed/",
    "Droid Life": "https://www.droid-life.com/feed/",
}

# These publish whole articles in their feeds and ask AI crawlers to stay off
# their pages, so the feed is used and the page is not read.
FEED_ONLY = {"MIT Technology Review", "IEEE Spectrum", "Semiconductor Engineering"}


# Publisher pages read per cycle, or two for each analysis call in a larger run.
# Later stories wait for the next cycle.
MAX_PAGE_LOOKUPS = 40
# The start of the article given to the analyzer. The whole text is stored.
MAX_ANALYSIS_CHARS = 20_000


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


def feed_text(entry):
    """The longest text in the feed item, which for some publishers is the whole article."""
    parts = [part.get("value") for part in entry.get("content") or [] if isinstance(part, dict)]
    parts += [entry.get("summary"), entry.get("description")]
    raw = max((part for part in parts if isinstance(part, str)), key=len, default="")
    if not has_story_text(raw):
        return ""
    if "<" not in raw:
        return html.unescape(raw).replace("\x00", "").strip()
    return article_text(f"<html><body><article>{raw}</article></body></html>")


def full_story(url, entry, policies):
    """Return the article text, where it came from and its page image."""
    publisher = publisher_for(url)
    fallback = feed_text(entry)
    minimum = MIN_FALLBACK_WORDS
    page, image = "", None
    if publisher in FEED_ONLY:
        minimum = MIN_PAGE_WORDS
    elif publisher:
        try:
            page, image = publisher_context(url, policies)
        except Exception as error:
            print(f"Publisher text unavailable: {type(error).__name__}")
    if word_count(page) >= MIN_PAGE_WORDS and word_count(page) >= word_count(fallback) * 0.7:
        return page, "page", image
    if word_count(fallback) >= minimum:
        return fallback, "feed", image
    return "", None, image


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
        payload = read_body(response, 4 * 1024 * 1024 + 1)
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
    page_limit = max(MAX_PAGE_LOOKUPS, 2 * (max_ai_calls or 0))
    duplicates = 0
    promotions = 0
    thin_articles = 0
    low_value = 0
    policies = {}

    def skip_for(fingerprint, interval):
        if cache_rejections:
            cursor.execute("""
                INSERT INTO synaptix_news_skip (url_hash, expires_at)
                VALUES (%s, CURRENT_TIMESTAMP + %s::interval)
                ON CONFLICT (url_hash) DO UPDATE SET expires_at = EXCLUDED.expires_at
            """, (fingerprint, interval))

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
        cursor.execute("""
            SELECT to_regclass('public.article_origins') IS NOT NULL,
                   to_regclass('public.article_texts') IS NOT NULL
        """)
        origins_available, texts_available = (cursor.fetchone() or (False, False))[:2]
        if not texts_available:
            print("Full article text is not being saved. Run db_setup.py --apply to add its table.")
        text_column, text_join = ("t.content", "LEFT JOIN article_texts t ON t.article_id = a.id") if texts_available else ("''", "")
        cursor.execute(f"""
            SELECT a.source, a.title, {text_column} FROM articles a {text_join}
            WHERE a.collected_at >= CURRENT_TIMESTAMP - INTERVAL '14 days'
            ORDER BY a.id DESC LIMIT 1500
        """)
        stored = list(cursor.fetchall())
        recent = StoryIndex(stored)
        # Publishers with the fewest recent stories go first, so a small budget
        # widens the mix. The rotation above settles ties.
        held = Counter(row[0] for row in stored)
        ordered_sources.sort(key=lambda source: held[source[0]])

        def read_feed(item):
            # One retry: some publishers occasionally send a feed that is cut short.
            for _ in range(2):
                try:
                    return fetch_feed(item[1]), None
                except Exception as error:
                    problem = type(error).__name__
            return None, problem

        feeds = []
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(read_feed, ordered_sources))
        for (source_name, rss_url), (feed, problem) in zip(ordered_sources, results):
            if problem:
                feed_errors += 1
                print(f"{source_name}: feed unavailable: {problem}")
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
            original_url = values["url"]
            values["url"] = clean_url(original_url)
            if values["url"] in seen_urls:
                existing_articles += 1
                continue
            seen_urls.add(values["url"])

            cursor.execute(
                """
                SELECT 1
                FROM articles
                WHERE url IN (%s, %s)
                LIMIT 1
                """,
                (values["url"], original_url),
            )
            if cursor.fetchone():
                print(f"⏭️ Already exists: {values['title'][:70]}")
                existing_articles += 1
                save_image(values)
                continue
            if is_promotion(values["title"]):
                promotions += 1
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
            publisher = publisher_for(values["url"])
            if publisher and publisher not in FEED_ONLY:
                if page_lookups >= page_limit:
                    budget_skipped += 1
                    continue
                page_lookups += 1
            text, origin, image = full_story(values["url"], entry, policies)
            values["image_url"] = values["image_url"] or image
            if not text:
                # A headline alone is not enough for an honest summary. Try again later.
                print(f"Not enough article text: {values['title'][:70]}")
                thin_articles += 1
                skip_for(fingerprint, "6 hours")
                continue
            if recent.is_copy(source_name, values["title"], text):
                print(f"Same story already stored: {values['title'][:70]}")
                duplicates += 1
                skip_for(fingerprint, "7 days")
                continue
            if reserve_analysis is not None and not reserve_analysis():
                budget_exhausted = True
                budget_skipped += 1
                continue
            ai_calls += 1
            print(f"\n🤖 Analyzing: {values['title'][:70]}")
            try:
                analysis = analyze_article(
                    values["title"],
                    text[:MAX_ANALYSIS_CHARS],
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
                skip_for(fingerprint, "7 days")
                continue

            # The analyzer keeps 1-2 for lists, event notices and promotion.
            if analysis["importance"] <= 2:
                print("Low-value post, skipped")
                low_value += 1
                skip_for(fingerprint, "7 days")
                continue

            category = analysis.get("category", "")
            companies = analysis.get("companies", [])
            technologies = analysis.get("technologies", [])
            importance = analysis.get("importance", 1)
            summary = analysis.get("summary", "")
            beginner_explanation = analysis.get("beginner_explanation", "")
            why_it_matters = analysis.get("why_it_matters", "")

            # One atomic statement, so a briefing is never saved without its text.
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
            insert = "WITH added AS (" + insert + " RETURNING id, url)"
            if origins_available:
                insert += """, origin AS (
                    INSERT INTO public.article_origins
                        (article_id, publisher_url, feed_url, analysis_input)
                    SELECT id, url, %s, %s FROM added)"""
                params += (rss_url, origin)
            if texts_available:
                insert += """, body AS (
                    INSERT INTO public.article_texts (article_id, content, word_count, origin)
                    SELECT id, %s, %s, %s FROM added)"""
                params += (text, word_count(text), origin)
            insert += " SELECT id FROM added"
            cursor.execute(insert, params)

            if cursor.rowcount == 1:
                new_articles += 1
                recent.add(source_name, values["title"], text)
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
    print(f"Copies of stored stories skipped: {duplicates}")
    print(f"Promotions skipped: {promotions}")
    print(f"Low-value posts skipped: {low_value}")
    print(f"Without enough article text: {thin_articles}")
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
            "budget_skipped": budget_skipped, "cached_rejections": cached_rejections,
            "duplicates": duplicates, "promotions": promotions,
            "low_value": low_value, "thin_articles": thin_articles}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Collect recent tech news stories.")
    parser.add_argument("--limit", type=int, default=10, help="Items per RSS source.")
    parser.add_argument("--max-ai-calls", type=int, default=None)
    parser.add_argument("--max-age-hours", type=int, default=None)
    args = parser.parse_args()
    collect_news(limit=args.limit, max_ai_calls=args.max_ai_calls, max_age_hours=args.max_age_hours)
