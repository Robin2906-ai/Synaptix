import json
import os

import psycopg

from openai_config import OPENAI_MODEL, get_openai_client, load_project_env


client = None
MODEL = OPENAI_MODEL


def _get_client():
    global client
    if client is None:
        client = get_openai_client()
    return client


def clean_companies():
    """Normalize stored company names using the configured OpenAI model."""
    load_project_env()
    connection = psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"))
    cursor = connection.cursor()

    try:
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

        for company_id, company_name in companies:
            print("\n--------------------------------------------")
            print(f"Company: {company_name}")
            print("--------------------------------------------")

            response = _get_client().chat.completions.create(
                store=False,
                model=MODEL,
                max_completion_tokens=300,
                reasoning_effort="low",
                response_format={"type": "json_object"},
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
                        "content": company_name,
                    },
                ],
            )

            result = response.choices[0].message.content
            if not result:
                print("❌ Empty AI response")
                continue

            try:
                data = json.loads(result)
                canonical_name = data.get("canonical_name", company_name).strip()
                print(f"→ {canonical_name}")

                if canonical_name != company_name:
                    cursor.execute(
                        """
                        SELECT id
                        FROM companies
                        WHERE LOWER(name) = LOWER(%s)
                        """,
                        (canonical_name,),
                    )
                    existing = cursor.fetchone()

                    if existing:
                        canonical_id = existing[0]
                        cursor.execute(
                            """
                            UPDATE article_companies
                            SET company_id = %s
                            WHERE company_id = %s
                            ON CONFLICT DO NOTHING
                            """,
                            (canonical_id, company_id),
                        )
                        cursor.execute(
                            """
                            DELETE FROM companies
                            WHERE id = %s
                            """,
                            (company_id,),
                        )
                    else:
                        cursor.execute(
                            """
                            UPDATE companies
                            SET name = %s
                            WHERE id = %s
                            """,
                            (canonical_name, company_id),
                        )

                    connection.commit()

            except Exception as error:
                print(f"❌ Error: {type(error).__name__}")
                connection.rollback()
    finally:
        cursor.close()
        connection.close()

    print("\n============================================")
    print("      COMPANY NORMALIZATION FINISHED")
    print("============================================")


if __name__ == "__main__":
    clean_companies()
