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
# OPENROUTER
# ============================================

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=api_key
)


# ============================================
# DATABASE
# ============================================

connection = psycopg.connect("dbname=technews")
cursor = connection.cursor()


# ============================================
# GET COMPANIES
# ============================================

cursor.execute(
    """
    SELECT id, name
    FROM companies
    ORDER BY name
    """
)

companies = cursor.fetchall()

print("\n============================================")
print("          COMPANY NORMALIZATION")
print("============================================")

print(f"Companies found: {len(companies)}")


# ============================================
# NORMALIZE EACH COMPANY NAME
# ============================================

for company_id, company_name in companies:

    print("\n--------------------------------------------")
    print(f"Company: {company_name}")
    print("--------------------------------------------")

    response = client.chat.completions.create(
        model="openai/gpt-4.1-mini",
        max_tokens=100,
        messages=[
            {
                "role": "system",
                "content": """
You normalize technology company names.

Return ONLY JSON.

Format:

{
    "canonical_name": "OpenAI"
}

Rules:

1. Convert alternate names into the standard company name.
2. "Anthropics" should become "Anthropic".
3. "NVIDIA Corporation" should become "NVIDIA".
4. "Alphabet Inc." should become "Google" only when
   the context clearly refers to Google.
5. Do not invent companies.
6. Keep organization names such as NASA when they are
   genuinely organizations, but do not worry about
   removing them yet.
7. Return only JSON.
"""
            },
            {
                "role": "user",
                "content": company_name
            }
        ]
    )

    result = response.choices[0].message.content

    if not result:
        print("❌ Empty AI response")
        continue

    import json

    try:

        data = json.loads(result)

        canonical_name = data.get(
            "canonical_name",
            company_name
        ).strip()

        print(f"→ {canonical_name}")

        if canonical_name != company_name:

            # Check whether canonical company already exists
            cursor.execute(
                """
                SELECT id
                FROM companies
                WHERE LOWER(name) = LOWER(%s)
                """,
                (canonical_name,)
            )

            existing = cursor.fetchone()

            if existing:

                canonical_id = existing[0]

                # Move article relationships
                cursor.execute(
                    """
                    UPDATE article_companies
                    SET company_id = %s
                    WHERE company_id = %s
                    ON CONFLICT DO NOTHING
                    """,
                    (
                        canonical_id,
                        company_id
                    )
                )

                # Remove old company
                cursor.execute(
                    """
                    DELETE FROM companies
                    WHERE id = %s
                    """,
                    (company_id,)
                )

            else:

                # Rename company
                cursor.execute(
                    """
                    UPDATE companies
                    SET name = %s
                    WHERE id = %s
                    """,
                    (
                        canonical_name,
                        company_id
                    )
                )

            connection.commit()

    except Exception as e:

        print(f"❌ Error: {e}")
        connection.rollback()


# ============================================
# FINISH
# ============================================

cursor.close()
connection.close()

print("\n============================================")
print("      COMPANY NORMALIZATION FINISHED")
print("============================================")