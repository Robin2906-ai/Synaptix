import psycopg


# ============================================
# DATABASE CONNECTION
# ============================================

connection = psycopg.connect("dbname=technews")
cursor = connection.cursor()


# ============================================
# KNOWN COMPANY NAME NORMALIZATIONS
# ============================================

normalizations = {
    "Anthropics": "Anthropic",
}


# ============================================
# NORMALIZE COMPANIES
# ============================================

print("\n============================================")
print("       COMPANY NORMALIZATION")
print("============================================")


for old_name, new_name in normalizations.items():

    print(f"\nChecking: {old_name} → {new_name}")

    # Find old company
    cursor.execute(
        """
        SELECT id
        FROM companies
        WHERE LOWER(name) = LOWER(%s)
        """,
        (old_name,)
    )

    old_company = cursor.fetchone()

    if not old_company:
        print(f"⏭️ {old_name} not found")
        continue

    old_company_id = old_company[0]

    # Check if canonical company already exists
    cursor.execute(
        """
        SELECT id
        FROM companies
        WHERE LOWER(name) = LOWER(%s)
        """,
        (new_name,)
    )

    new_company = cursor.fetchone()

    if new_company:

        new_company_id = new_company[0]

        print(
            f"Found existing canonical company: "
            f"{new_name}"
        )

        # Copy relationships to canonical company
        cursor.execute(
            """
            INSERT INTO article_companies
            (
                article_id,
                company_id
            )
            SELECT
                article_id,
                %s
            FROM article_companies
            WHERE company_id = %s
            ON CONFLICT DO NOTHING
            """,
            (
                new_company_id,
                old_company_id
            )
        )

        # Remove old relationships
        cursor.execute(
            """
            DELETE FROM article_companies
            WHERE company_id = %s
            """,
            (old_company_id,)
        )

        # Remove old company
        cursor.execute(
            """
            DELETE FROM companies
            WHERE id = %s
            """,
            (old_company_id,)
        )

        print("✅ Merged successfully")

    else:

        # Simply rename if canonical name doesn't exist
        cursor.execute(
            """
            UPDATE companies
            SET name = %s
            WHERE id = %s
            """,
            (
                new_name,
                old_company_id
            )
        )

        print("✅ Renamed successfully")


# ============================================
# COMMIT
# ============================================

connection.commit()


# ============================================
# CLOSE
# ============================================

cursor.close()
connection.close()


print("\n============================================")
print("     NORMALIZATION FINISHED")
print("============================================")