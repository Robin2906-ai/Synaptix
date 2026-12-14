import os
import psycopg

from dotenv import load_dotenv
from openai import OpenAI


# ============================================
# LOAD ENVIRONMENT
# ============================================

load_dotenv()

api_key = os.getenv("OPENROUTER_API_KEY")

if not api_key:
    raise ValueError("OPENROUTER_API_KEY not found")


# ============================================
# OPENROUTER CLIENT
# ============================================

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=api_key
)


# ============================================
# GET COMPANY ARTICLES
# ============================================

def get_company_articles(company_name):

    connection = psycopg.connect("dbname=technews")
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            c.name,
            a.id,
            a.title,
            a.source,
            a.url,
            a.category,
            a.importance,
            a.ai_summary,
            a.beginner_explanation,
            a.why_it_matters,
            a.published_at
        FROM article_companies ac
        JOIN companies c
            ON ac.company_id = c.id
        JOIN articles a
            ON ac.article_id = a.id
        WHERE LOWER(c.name) = LOWER(%s)
        ORDER BY a.importance DESC, a.id DESC
        """,
        (company_name,)
    )

    results = cursor.fetchall()

    cursor.close()
    connection.close()

    return results


# ============================================
# BUILD COMPANY CONTEXT
# ============================================

def build_company_context(articles):

    context_parts = []

    for i, article in enumerate(articles, start=1):

        (
            company,
            article_id,
            title,
            source,
            url,
            category,
            importance,
            summary,
            beginner_explanation,
            why_it_matters,
            published_at
        ) = article

        context = f"""
ARTICLE {i}

Article ID: {article_id}

Title:
{title}

Source:
{source}

URL:
{url}

Category:
{category}

Importance:
{importance}/10

Published:
{published_at}

Summary:
{summary}

Beginner Explanation:
{beginner_explanation}

Why It Matters:
{why_it_matters}
"""

        context_parts.append(context)

    return "\n".join(context_parts)


# ============================================
# GENERATE COMPANY INTELLIGENCE
# ============================================

def generate_company_intelligence(company_name, context):

    response = client.chat.completions.create(
        model="openai/gpt-4.1-mini",
        max_tokens=1600,
        messages=[
            {
                "role": "system",
                "content": """
You are a technology intelligence analyst.

Create a company intelligence briefing using ONLY
the provided news articles.

Do not use outside knowledge.

Do not invent facts.

Your briefing must contain:

1. Company Overview
2. Key Technology Areas
3. Major Developments
4. Important News
5. Why These Developments Matter
6. Overall Intelligence Summary

Rules:

- Every factual claim must have a citation.
- Use citations like [Article 1], [Article 2].
- Only cite information actually supported by that article.
- Clearly distinguish facts from interpretation.
- Do not make unsupported predictions.
- Explain technical terms for a technology fresher.
- If the articles do not provide enough information,
  explicitly say so.
- Do not create URLs.
- Do not use markdown tables.
- Keep the briefing structured and readable.
"""
            },
            {
                "role": "user",
                "content": f"""
COMPANY:

{company_name}


NEWS ARTICLES:

{context}


Create a company intelligence briefing for {company_name}.
Use only the provided articles.
"""
            }
        ]
    )

    result = response.choices[0].message.content

    if not result:
        raise ValueError("LLM returned an empty response")

    return result


# ============================================
# COMPLETE COMPANY INTELLIGENCE PIPELINE
# ============================================

def analyze_company(company_name):

    print("\n🔎 Searching company database...")

    articles = get_company_articles(company_name)

    if not articles:

        return (
            f"No articles were found for '{company_name}'.",
            []
        )

    print(f"📰 Found {len(articles)} articles")

    context = build_company_context(articles)

    print("🤖 Generating company intelligence...")

    intelligence = generate_company_intelligence(
        company_name,
        context
    )

    sources = []

    for i, article in enumerate(articles, start=1):

        (
            company,
            article_id,
            title,
            source,
            url,
            category,
            importance,
            summary,
            beginner_explanation,
            why_it_matters,
            published_at
        ) = article

        sources.append(
            {
                "number": i,
                "article_id": article_id,
                "title": title,
                "source": source,
                "url": url,
                "importance": importance
            }
        )

    return intelligence, sources


# ============================================
# TEST
# ============================================

if __name__ == "__main__":

    print("\n============================================")
    print("        COMPANY INTELLIGENCE SYSTEM")
    print("============================================")

    company_name = input(
        "\nEnter company name: "
    ).strip()

    if not company_name:

        print("❌ Company name cannot be empty.")

    else:

        try:

            intelligence, sources = analyze_company(
                company_name
            )

            # ------------------------------------
            # INTELLIGENCE
            # ------------------------------------

            print("\n============================================")
            print("          COMPANY INTELLIGENCE")
            print("============================================")

            print(intelligence)

            # ------------------------------------
            # SOURCES
            # ------------------------------------

            print("\n============================================")
            print("                  SOURCES")
            print("============================================")

            for source in sources:

                print(
                    f"\n[Article {source['number']}] "
                    f"{source['title']}"
                )

                print(
                    f"Source: {source['source']}"
                )

                print(
                    f"URL: {source['url']}"
                )

                print(
                    f"Importance: "
                    f"{source['importance']}/10"
                )

            print("\n============================================")
            print("          ANALYSIS COMPLETE")
            print("============================================")

        except Exception as e:

            print("\n❌ ERROR:")
            print(e)


