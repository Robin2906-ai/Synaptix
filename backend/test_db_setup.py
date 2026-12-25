import unittest
from unittest.mock import MagicMock
from db_setup import REQUIRED_COLUMNS, OPERATIONAL_COLUMNS, VECTOR_TABLES, schema_status, setup_database


class BootstrapTests(unittest.TestCase):
    def make_conn(self, missing=None, invalid=None, operational=False):
        conn = MagicMock()
        columns = [(table, col) for table, cols in ({**REQUIRED_COLUMNS, **OPERATIONAL_COLUMNS} if operational else REQUIRED_COLUMNS).items()
                   for col in cols if (table, col) != missing]
        vectors = [(table, "vector(128)" if table == invalid else "vector(384)")
                   for table in VECTOR_TABLES]
        conn.cursor.return_value.__enter__.return_value.fetchall.side_effect = [columns, vectors]
        return conn

    def test_dry_run_does_not_connect(self):
        self.assertEqual(setup_database(), {"mode": "dry-run", "database_access": False})

    def test_ready(self):
        self.assertTrue(schema_status(self.make_conn())["ready"])

    def test_missing_column(self):
        status = schema_status(self.make_conn(missing=("articles", "title")))
        self.assertFalse(status["ready"])
        self.assertEqual(status["missing_columns"], ["articles.title"])

    def test_vector_dimension_mismatch(self):
        status = schema_status(self.make_conn(invalid="article_chunks_v2"))
        self.assertFalse(status["ready"])
        self.assertEqual(status["invalid_vectors"], ["article_chunks_v2"])

    def test_operational_preflight_rejects_legacy_schema(self):
        result = schema_status(self.make_conn(), operational=True)
        self.assertFalse(result["ready"])
        self.assertIn("synaptix_refresh_state.status", result["missing_columns"])
        self.assertTrue(schema_status(self.make_conn(operational=True), operational=True)["ready"])


if __name__ == "__main__":
    unittest.main()
