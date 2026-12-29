import unittest
from unittest.mock import patch, MagicMock

from fastapi.testclient import TestClient
import api

ROW = (1, "Example story", "Example", "https://example.invalid", "AI", ["Example Co"], ["AI"], 7,
       "Summary", "Explanation", "Why it matters", None)


class ArticleSearchTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(api.app)
        self.connection = MagicMock()
        self.cursor = self.connection.__enter__.return_value.cursor.return_value.__enter__.return_value

    def story_query(self):
        return next(call.args for call in self.cursor.execute.call_args_list if "FROM articles" in call.args[0])

    def test_literal_search_and_filters_are_bound(self):
        self.cursor.fetchall.return_value = [ROW, ROW]
        with patch.object(api, "get_connection", return_value=self.connection):
            result = self.client.post("/articles/search", json={"query":"%' OR 1=1", "company":"Example Co", "category":"AI", "limit":1})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.headers["cache-control"], "no-store")
        self.assertTrue(result.json()["has_more"])
        sql, params = self.story_query()
        self.assertNotIn("%'", sql)
        self.assertIn("%'", params)
        self.assertIn("Example Co", params)
        self.assertEqual(params[-2:], (2, 0))

    def test_saved_ids_can_find_old_articles(self):
        self.cursor.fetchall.return_value = [ROW]
        with patch.object(api, "get_connection", return_value=self.connection):
            result = self.client.post("/articles/search", json={"ids":[1, 200], "offset":50})
        self.assertEqual(result.json()["articles"][0]["id"], 1)
        self.assertIn([1, 200], self.story_query()[1])
        self.assertEqual(self.story_query()[1][-1], 50)

    def test_empty_bookmarks_do_not_fetch_all_stories(self):
        with patch.object(api, "get_connection") as connect:
            result = self.client.post("/articles/search", json={"ids":[]})
        self.assertEqual(result.json()["articles"], [])
        connect.assert_not_called()

    def test_bounds_and_redacted_validation(self):
        with patch.object(api, "get_connection") as connect:
            result = self.client.post("/articles/search", json={"query":"sensitive"*100})
        self.assertEqual(result.status_code, 422)
        self.assertNotIn("sensitive", result.text)
        connect.assert_not_called()

    def test_repeated_terms_only_scan_once(self):
        self.cursor.fetchall.return_value = []
        with patch.object(api, "get_connection", return_value=self.connection):
            result = self.client.post("/articles/search", json={"query":"GPU gpu GPU AI"})
        self.assertEqual(result.status_code, 200)
        sql, params = self.story_query()
        self.assertEqual(params[:2], ("gpu", "ai"))
        self.assertEqual(sql.count("strpos("), 2)
