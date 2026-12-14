import os
import psycopg

from dotenv import load_dotenv
from openai import OpenAI
from sentence_transformers import SentenceTransformer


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
# EMBEDDING MODEL
# ============================================

print("Loading embedding model...")

model = SentenceTransformer("all-MiniLM-L6-v2")

print("Embedding model loaded!")


# ============================================
# RETRIEVE RELEVANT ARTICLES
# ============================================

def retrieve_articles(query, limit=5):

    query_embedding = model.encode(query)

    embedding_string = "[" + ",".join(
        str(float(value))
        for value in query_embedding
    ) + "]"

    connection = psycopg.connect("dbname=technews")
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            a.id,
            a.title,
            a.source,
            a.url,
            a.category,
            a.importance,
            a.ai_summary,
            a.beginner_explanation,
            a.why_it_matters,
            e.embedding <=> %s::vector AS distance
        FROM article_embeddings e
        JOIN articles a
            ON e.article_id = a.id
        WHERE a.is_tech = TRUE
        ORDER BY e.embedding <=> %s::vector
        LIMIT %s
        """,
        (
            embedding_string,
            embedding_string,
            limit
        )
    )

    results = cursor.fetchall()

    cursor.close()
    connection.close()

    return results


# ============================================
# BUILD CONTEXT
# ============================================

def build_context(results):

    context_parts = []

    for i, article in enumerate(results, start=1):

        (
            article_id,
            title,
            source,
            url,
            category,
            importance,
            summary,
            beginner_explanation,
            why_it_matters,
            distance
        ) = article

        context = f"""
ARTICLE {i}

Article ID:
{article_id}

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
# GENERATE WHAT-IF ANALYSIS
# ============================================

def generate_what_if_analysis(question, context):

    response = client.chat.completions.create(
        model="openai/gpt-4.1-mini",
        max_tokens=1800,
        messages=[
            {
                "role": "system",
                "content": """
You are a technology intelligence analyst specializing
in counterfactual and scenario analysis.

The user will ask a WHAT-IF question.

Your job is to analyze the hypothetical scenario using
ONLY the provided article context.

IMPORTANT:

A what-if scenario is NOT a real event.

Never present the hypothetical outcome as a confirmed fact.

You must clearly separate:

1. KNOWN FACTS
   Facts directly supported by the provided articles.

2. COUNTERFACTUAL CHANGE
   What the user is changing in the hypothetical scenario.

3. ASSUMPTIONS
   Conditions that must be assumed because the articles
   do not provide enough information.

4. POSSIBLE OUTCOMES
   Reasoned consequences that could plausibly happen
   under the stated assumptions.

5. RISKS AND UNCERTAINTIES
   Factors that could cause the outcome to differ.

6. OVERALL ASSESSMENT
   A concise conclusion about the scenario.

7. CONFIDENCE
   High, Medium, or Low.

CITATION RULES:

- Cite factual claims using [Article 1], [Article 2], etc.
- Only cite information actually supported by the article.
- Do not invent citations.
- Do not create article numbers that do not exist.
- Hypothetical outcomes do NOT need citations unless they
  directly refer to a factual claim from an article.

REASONING RULES:

- Do not use outside knowledge as if it came from the articles.
- Do not invent financial figures.
- Do not invent company strategies.
- Do not claim that a hypothetical outcome will definitely happen.
- Use phrases such as:
  "could",
  "might",
  "would likely",
  "assuming that",
  "one possible outcome is".

If the articles do not contain enough information to
meaningfully analyze the scenario, say so clearly.

The user may be a technology fresher, so explain
technical concepts in simple language.

Do not use markdown tables.

Use the following structure:

KNOWN FACTS
- ...

COUNTERFACTUAL CHANGE
- ...

ASSUMPTIONS
- ...

POSSIBLE OUTCOMES
- ...

RISKS AND UNCERTAINTIES
- ...

OVERALL ASSESSMENT
- ...

CONFIDENCE
- High / Medium / Low
"""
            },
            {
                "role": "user",
                "content": f"""
WHAT-IF QUESTION:

{question}


ARTICLE CONTEXT:

{context}


Analyze the hypothetical scenario.

Remember:

- Facts must come from the articles.
- Assumptions must be clearly labeled.
- Possible outcomes are scenarios, not facts.
- Do not present speculation as certainty.
"""
            }
        ]
    )

    result = response.choices[0].message.content

    if not result:
        raise ValueError("LLM returned an empty response")

    return result


# ============================================
# COMPLETE WHAT-IF PIPELINE
# ============================================

def analyze_what_if(question):

    print("\n🔎 Finding relevant technology news...")

    results = retrieve_articles(
        question,
        limit=5
    )

    if not results:

        return (
            "I could not find relevant technology articles "
            "to analyze this scenario.",
            []
        )

    print(
        f"📚 Retrieved {len(results)} relevant articles"
    )

    context = build_context(results)

    print("🧠 Analyzing counterfactual scenario...")

    analysis = generate_what_if_analysis(
        question,
        context
    )

    sources = []

    for i, article in enumerate(results, start=1):

        (
            article_id,
            title,
            source,
            url,
            category,
            importance,
            summary,
            beginner_explanation,
            why_it_matters,
            distance
        ) = article

        sources.append(
            {
                "number": i,
                "article_id": article_id,
                "title": title,
                "source": source,
                "url": url,
                "category": category,
                "distance": distance
            }
        )

    return analysis, sources


# ============================================
# TEST WHAT-IF ENGINE
# ============================================

if __name__ == "__main__":

    print("\n============================================")
    print("        WHAT-IF INTELLIGENCE ENGINE")
    print("============================================")

    question = input(
        "\nEnter a what-if scenario: "
    ).strip()

    if not question:

        print("\n❌ Question cannot be empty.")

    else:

        try:

            analysis, sources = analyze_what_if(
                question
            )

            # ------------------------------------
            # ANALYSIS
            # ------------------------------------

            print("\n============================================")
            print("             WHAT-IF ANALYSIS")
            print("============================================")

            print(analysis)

            # ------------------------------------
            # SOURCES
            # ------------------------------------

            print("\n============================================")
            print("             SUPPORTING SOURCES")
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
                    f"Category: {source['category']}"
                )

                print(
                    f"URL: {source['url']}"
                )

                print(
                    f"Similarity distance: "
                    f"{source['distance']:.4f}"
                )

            print("\n============================================")
            print("          WHAT-IF ANALYSIS COMPLETE")
            print("============================================")

        except Exception as e:

            print("\n============================================")
            print("                  ERROR")
            print("============================================")

            print(e)

            print("============================================")