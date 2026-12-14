# pyrefly: ignore [missing-import]
import feedparser
# pyrefly: ignore [missing-import]
import psycopg

from ai_analyzer import analyze_article


# ============================================
# 1. RSS SOURCES
# ============================================

sources = {
    "Ars Technica":
        "https://feeds.arstechnica.com/arstechnica/index",

    "Hacker News":
        "https://hnrss.org/frontpage",

    "OpenAI":
        "https://openai.com/news/rss.xml",

    "Google AI":
        "https://blog.google/technology/ai/rss/",
}


# ============================================
# 2. CONNECT TO DATABASE
# ============================================

connection = psycopg.connect(
    "dbname=technews"
)

cursor = connection.cursor()


# ============================================
# 3. COUNTERS
# ============================================

new_articles = 0
existing_articles = 0
old_articles = 0
invalid_articles = 0
non_tech_articles = 0
ai_errors = 0


# ============================================
# 4. COLLECT FROM EACH SOURCE
# ============================================

for source_name, rss_url in sources.items():

    print("\n========================================")
    print(f"Collecting from: {source_name}")
    print("========================================")

    feed = feedparser.parse(rss_url)

    print(
        f"Found {len(feed.entries)} articles in RSS feed"
    )

    print("Processing first 10 articles")


    # ========================================
    # PROCESS ARTICLES
    # ========================================

    for article in feed.entries[:10]:

        title = article.get("title", "").strip()

        url = article.get("link", "").strip()

        description = article.get(
            "description",
            ""
        ).strip()

        published = article.get(
            "published",
            ""
        ).strip()


        # ====================================
        # VALIDATION
        # ====================================

        if not title or not url:

            print(
                "⚠️ Skipping invalid article"
            )

            invalid_articles += 1

            continue


        # ====================================
        # CHECK DUPLICATE
        # ====================================

        cursor.execute(
            """
            SELECT 1
            FROM articles
            WHERE url = %s
            LIMIT 1
            """,
            (url,)
        )

        already_exists = cursor.fetchone()


        if already_exists:

            print(
                f"⏭️ Already exists: {title[:70]}"
            )

            existing_articles += 1

            continue


        # ====================================
        # AI ANALYSIS
        # ====================================

        print(
            f"\n🤖 Analyzing: {title[:70]}"
        )

        try:

            analysis = analyze_article(
                title,
                description
            )

        except Exception as e:

            print(
                f"❌ AI error: {e}"
            )

            ai_errors += 1

            continue


        # ====================================
        # CHECK IF TECHNOLOGY
        # ====================================

        is_tech = analysis.get(
            "is_tech",
            False
        )


        if not is_tech:

            print(
                "🚫 Not technology — skipped"
            )

            non_tech_articles += 1

            continue


        # ====================================
        # GET AI INFORMATION
        # ====================================

        category = analysis.get(
            "category",
            ""
        )

        companies = analysis.get(
            "companies",
            []
        )

        technologies = analysis.get(
            "technologies",
            []
        )

        importance = analysis.get(
            "importance",
            1
        )

        summary = analysis.get(
            "summary",
            ""
        )

        beginner_explanation = analysis.get(
            "beginner_explanation",
            ""
        )

        why_it_matters = analysis.get(
            "why_it_matters",
            ""
        )


        # ====================================
        # SAVE TO DATABASE
        # ====================================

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

            VALUES
            (
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s
            )

            ON CONFLICT (url)
            DO NOTHING
            """,

            (
                title,
                description,
                url,
                source_name,
                published,
                is_tech,
                category,
                companies,
                technologies,
                importance,
                summary,
                beginner_explanation,
                why_it_matters
            )
        )


        # ====================================
        # COUNT NEW ARTICLE
        # ====================================

        if cursor.rowcount == 1:

            new_articles += 1

            print(
                "✅ Technology article saved!"
            )

            print(
                f"   Category: {category}"
            )

            print(
                f"   Importance: {importance}/10"
            )

        else:

            existing_articles += 1


# ============================================
# 5. SAVE CHANGES
# ============================================

connection.commit()


# ============================================
# 6. CLOSE DATABASE
# ============================================

cursor.close()

connection.close()


# ============================================
# 7. FINAL REPORT
# ============================================

print("\n")
print("============================================")
print("          COLLECTION FINISHED")
print("============================================")

print(
    f"🆕 New tech articles added: {new_articles}"
)

print(
    f"⏭️ Existing articles skipped: {existing_articles}"
)

print(
    f"📅 Old articles skipped: {old_articles}"
)

print(
    f"🚫 Non-tech articles skipped: {non_tech_articles}"
)

print(
    f"⚠️ Invalid articles skipped: {invalid_articles}"
)

print(
    f"❌ AI errors: {ai_errors}"
)

print("============================================")