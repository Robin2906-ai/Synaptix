import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from datetime import datetime

from news_collector import article_values, published_at, collect_news


class FeedEntryTests(unittest.TestCase):
    def test_normalizes_entry(self):
        entry = {
            "title": "  A story  ",
            "link": " https://example.com/story ",
            "summary": "Summary",
            "published_parsed": (2026, 8, 29, 10, 30, 0, 0, 241, 0),
        }

        self.assertEqual(
            article_values(entry, "Example"),
            {
                "title": "A story",
                "description": "Summary",
                "url": "https://example.com/story",
                "source": "Example",
                "published_at": datetime(2026, 8, 29, 10, 30),
            },
        )

    def test_rejects_entry_without_url_or_title(self):
        self.assertIsNone(article_values({"title": "Story"}, "Example"))
        self.assertIsNone(article_values({"link": "https://example.com"}, "Example"))

    def test_missing_publication_time_is_allowed(self):
        self.assertIsNone(published_at({}))


class CollectorBudgetTests(unittest.TestCase):
    def test_maximum_ai_invocations(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchone.return_value = None
        conn.cursor.return_value.rowcount = 1
        feed = SimpleNamespace(entries=[
            {"title": f"Article {i}", "link": f"https://example.org/{i}"} for i in range(3)
        ])
        with (patch("news_collector.psycopg.connect", return_value=conn),
              patch("news_collector.fetch_feed", return_value=feed),
              patch.dict("news_collector.sources", {"Test": "https://example.org/feed"}, clear=True),
              patch("news_collector.analyze_article", return_value={"is_tech": True}) as analyze):
            report = collect_news(limit=3, max_ai_calls=1)
        self.assertEqual(report["ai_calls"], 1)
        self.assertEqual(report["budget_skipped"], 2)
        analyze.assert_called_once()

    def test_denied_reservation_never_invokes_analyzer(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchone.return_value = None
        feed = SimpleNamespace(entries=[
            {"title": f"Fixture {i}", "link": f"https://example.invalid/{i}"} for i in range(2)])
        from unittest.mock import Mock
        reserve = Mock(return_value=False)
        with (patch("news_collector.psycopg.connect", return_value=conn),
              patch("news_collector.fetch_feed", return_value=feed),
              patch.dict("news_collector.sources", {"Test": "https://example.invalid/feed"}, clear=True),
              patch("news_collector.analyze_article") as analyze):
            report = collect_news(limit=2, max_ai_calls=2, reserve_analysis=reserve)
        reserve.assert_called_once()
        analyze.assert_not_called()
        self.assertEqual(report["budget_skipped"], 2)

    def test_cached_nontech_story_skips_paid_analysis(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchone.side_effect = [None, (1,)]
        feed = SimpleNamespace(entries=[{"title":"Public fixture","link":"https://example.invalid/story"}])
        with (patch("news_collector.psycopg.connect", return_value=conn),
              patch("news_collector.fetch_feed", return_value=feed),
              patch.dict("news_collector.sources", {"Test": "https://example.invalid/feed"}, clear=True),
              patch("news_collector.analyze_article") as analyze):
            report = collect_news(limit=1, max_ai_calls=1, cache_rejections=True)
        analyze.assert_not_called()
        self.assertEqual(report["cached_rejections"], 1)

    def test_invalid_url_scheme(self):
        self.assertIsNone(article_values({"title": "Bad", "link": "javascript:alert(1)"}, "Source"))


if __name__ == "__main__":
    unittest.main()
