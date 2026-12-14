# pyrefly: ignore [missing-import]
import psycopg

from ai_analyzer import analyze_article


# ============================================
# 1. CONNECT TO DATABASE
# ============================================

connection = psycopg.connect(
    "dbname=technews"
)

cursor = connection.cursor()


# ============================================
# 2. GET UNANALYZED ARTICLES
# ============================================

cursor.execute(
    """
    SELECT
        id,
        title,
        description
    FROM articles
    WHERE is_tech IS NULL
    ORDER BY id
    """
)

articles = cursor.fetchall()


print("\n============================================")
print("        AI BACKFILL STARTED")
print("============================================")

print(
    f"Articles waiting for analysis: {len(articles)}"
)


# ============================================
# 3. COUNTERS
# ============================================

processed = 0
tech_articles = 0
non_tech_articles = 0
errors = 0


# ============================================
# 4. PROCESS EACH ARTICLE
# ============================================

for article_id, title, description in articles:

    print("\n--------------------------------------------")
    print(f"Article ID: {article_id}")
    print(f"Title: {title[:100]}")
    print("--------------------------------------------")


    try:

        # ------------------------------------
        # SEND ARTICLE TO AI
        # ------------------------------------

        analysis = analyze_article(
            title,
            description or ""
        )


        # ------------------------------------
        # GET AI RESULTS
        # ------------------------------------

        is_tech = analysis.get(
            "is_tech",
            False
        )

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


        # ------------------------------------
        # UPDATE DATABASE
        # ------------------------------------

        cursor.execute(
            """
            UPDATE articles

            SET
                is_tech = %s,
                category = %s,
                companies = %s,
                technologies = %s,
                importance = %s,
                ai_summary = %s,
                beginner_explanation = %s,
                why_it_matters = %s

            WHERE id = %s
            """,

            (
                is_tech,
                category,
                companies,
                technologies,
                importance,
                summary,
                beginner_explanation,
                why_it_matters,
                article_id
            )
        )


        # ------------------------------------
        # UPDATE COUNTERS
        # ------------------------------------

        processed += 1


        if is_tech:

            tech_articles += 1

            print("🤖 TECH ✅")
            print(f"Category: {category}")
            print(f"Importance: {importance}/10")

        else:

            non_tech_articles += 1

            print("🚫 NOT TECH")


        # ------------------------------------
        # SAVE AFTER EACH ARTICLE
        # ------------------------------------

        connection.commit()


    except Exception as e:

        errors += 1

        print(f"❌ Error: {e}")

        connection.rollback()


# ============================================
# 5. CLOSE DATABASE
# ============================================

cursor.close()

connection.close()


# ============================================
# 6. FINAL REPORT
# ============================================

print("\n")
print("============================================")
print("          BACKFILL FINISHED")
print("============================================")

print(f"Processed: {processed}")
print(f"Tech articles: {tech_articles}")
print(f"Non-tech articles: {non_tech_articles}")
print(f"Errors: {errors}")

print("============================================")