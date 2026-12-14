import unittest
from datetime import datetime

from news_collector import article_values, published_at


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


if __name__ == "__main__":
    unittest.main()
