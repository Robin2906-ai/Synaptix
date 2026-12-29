import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from datetime import datetime, timedelta, timezone

from news_collector import article_values, published_at, collect_news, fetch_feed
from ai_analyzer import validate_analysis

VALID_ANALYSIS = {"is_tech": True, "category": "AI", "companies": [], "technologies": ["GPU"], "importance": 7, "summary": "Summary", "beginner_explanation": "Explanation", "why_it_matters": "Impact"}


def story(name):
    """Distinct article text, long enough to be stored."""
    return " ".join(f"{name}word{i}" for i in range(160))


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
                "image_url": None,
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
            {"title": f"Article {i}", "link": f"https://example.org/{i}", "summary": story(i)} for i in range(3)
        ])
        with (patch("news_collector.psycopg.connect", return_value=conn),
              patch("news_collector.fetch_feed", return_value=feed),
              patch.dict("news_collector.sources", {"Test": "https://example.org/feed"}, clear=True),
              patch("news_collector.analyze_article", return_value=VALID_ANALYSIS) as analyze):
            report = collect_news(limit=3, max_ai_calls=1)
        self.assertEqual(report["ai_calls"], 1)
        self.assertEqual(report["budget_skipped"], 2)
        analyze.assert_called_once()
        self.assertTrue(conn.cursor.return_value.execute.called)
        self.assertTrue(conn.commit.call_count == 0)
        self.assertEqual(report["new_articles"], 1)

    def test_denied_reservation_never_invokes_analyzer(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchone.return_value = None
        feed = SimpleNamespace(entries=[
            {"title": f"Fixture {i}", "link": f"https://example.invalid/{i}", "summary": story(i)} for i in range(2)])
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
        conn.cursor.return_value.fetchone.side_effect = [None, None, (1,)]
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

    def test_bad_analysis_skipped_and_next_article_saved(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchone.return_value = None
        conn.cursor.return_value.rowcount = 1
        feed = SimpleNamespace(entries=[{"title": f"Fixture {i}", "link": f"https://example.invalid/{i}", "summary": story(i)} for i in range(2)])
        with (patch("news_collector.psycopg.connect", return_value=conn) as connect,
              patch("news_collector.fetch_feed", return_value=feed),
              patch.dict("news_collector.sources", {"Test": "https://example.invalid/feed"}, clear=True),
              patch("news_collector.analyze_article", side_effect=[{"is_tech":"false"}, VALID_ANALYSIS])):
            report = collect_news(limit=2, max_ai_calls=2)
        self.assertEqual((report["new_articles"], report["ai_errors"], report["ai_calls"]), (1, 1, 2))
        self.assertTrue(connect.call_args.kwargs["autocommit"])

    def test_future_article_does_not_consume_budget(self):
        future = (datetime.now(timezone.utc) + timedelta(days=2)).utctimetuple()
        feed = SimpleNamespace(entries=[{"title":"Future","link":"https://example.invalid/future","published_parsed":future}])
        conn = MagicMock()
        conn.cursor.return_value.fetchone.return_value = None
        with (patch("news_collector.psycopg.connect", return_value=conn),
              patch("news_collector.fetch_feed", return_value=feed),
              patch.dict("news_collector.sources", {"Test": "https://example.invalid/feed"}, clear=True),
              patch("news_collector.analyze_article") as analyze):
            report = collect_news(max_ai_calls=1, max_age_hours=72)
        analyze.assert_not_called()
        self.assertEqual(report["invalid_articles"], 1)

    def test_payload_bounds_and_malformed_fields(self):
        self.assertIsNone(article_values({"title": 123, "link": "https://example.invalid/"}, "Test"))
        self.assertIsNone(article_values({"title": "T", "link": "https://user:pass@example.invalid/"}, "Test"))
        self.assertIsNone(published_at({"published_parsed": (2026, 99, 1, 0, 0, 0)}))
        value = article_values({"title": "a" * 600, "link": "https://example.invalid/", "summary":"b" * 20000}, "Test")
        self.assertEqual((len(value["title"]),len(value["description"])), (500,12000))

    def test_invalid_empty_feed_reported_as_error(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b"<html>Error</html>"
        with patch("news_collector.urlopen", return_value=response):
            with self.assertRaises(ValueError):
                fetch_feed("https://example.invalid/feed")

    def test_analysis_schema_rejects_bad_types(self):
        for malformed in (None, [], {"is_tech":"true"}, {**VALID_ANALYSIS, "importance":True}, {**VALID_ANALYSIS, "companies":"NVIDIA"}):
            with self.assertRaises(ValueError):
                validate_analysis(malformed)
        self.assertEqual(validate_analysis({"is_tech":False}), {"is_tech":False})


if __name__ == "__main__":
    unittest.main()
