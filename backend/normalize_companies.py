import os

import psycopg

from openai_config import load_project_env


DEFAULT_NORMALIZATIONS = {
    "Anthropics": "Anthropic",
}


def normalize_companies(normalizations=None):
    """Merge or rename known duplicate company names in PostgreSQL."""
    load_project_env()
    mapping = normalizations or DEFAULT_NORMALIZATIONS

    connection = psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"))
    cursor = connection.cursor()

    print("\n============================================")
    print("       COMPANY NORMALIZATION")
    print("============================================")

    try:
        for old_name, new_name in mapping.items():
            print(f"\nChecking: {old_name} → {new_name}")

            cursor.execute(
                """
                SELECT id
                FROM companies
                WHERE LOWER(name) = LOWER(%s)
                """,
                (old_name,),
            )
            old_company = cursor.fetchone()
            if not old_company:
                print(f"⏭️ {old_name} not found")
                continue

            old_company_id = old_company[0]
            cursor.execute(
                """
                SELECT id
                FROM companies
                WHERE LOWER(name) = LOWER(%s)
                """,
                (new_name,),
            )
            new_company = cursor.fetchone()

            if new_company:
                new_company_id = new_company[0]
                print(f"Found existing canonical company: {new_name}")
                cursor.execute(
                    """
                    INSERT INTO article_companies (article_id, company_id)
                    SELECT article_id, %s
                    FROM article_companies
                    WHERE company_id = %s
                    ON CONFLICT DO NOTHING
                    """,
                    (new_company_id, old_company_id),
                )
                cursor.execute(
                    """
                    DELETE FROM article_companies
                    WHERE company_id = %s
                    """,
                    (old_company_id,),
                )
                cursor.execute(
                    """
                    DELETE FROM companies
                    WHERE id = %s
                    """,
                    (old_company_id,),
                )
                print("✅ Merged successfully")
            else:
                cursor.execute(
                    """
                    UPDATE companies
                    SET name = %s
                    WHERE id = %s
                    """,
                    (new_name, old_company_id),
                )
                print("✅ Renamed successfully")

        connection.commit()
    finally:
        cursor.close()
        connection.close()

    print("\n============================================")
    print("     NORMALIZATION FINISHED")
    print("============================================")


if __name__ == "__main__":
    normalize_companies()
