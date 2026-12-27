import unittest
from collections import deque
from unittest.mock import patch

import original_excerpt as source


class OriginalExcerptTests(unittest.TestCase):
    def setUp(self):
        starts = patch.object(source, "_starts", deque())
        starts.start()
        self.addCleanup(starts.stop)

    @patch.object(source, "publisher_context")
    def test_denied_before_network(self, fetch):
        for url in ["https://example.invalid", "http://openai.com/", None]:
            self.assertIsNone(source.fetch_excerpt(url))
        fetch.assert_not_called()

    @patch.object(source, "publisher_context")
    def test_bounded_and_never_uses_summary(self, fetch):
        url = "https://openai.com/news/story/"
        fetch.side_effect = [("word " * 70, None), ("", None), TimeoutError()]
        result = source.fetch_excerpt(url)
        self.assertEqual(result["publisher"], "OpenAI")
        self.assertEqual(len(result["excerpt"].split()), 25)
        self.assertTrue(result["excerpt"].endswith("…"))
        self.assertIsNone(source.fetch_excerpt(url))
        self.assertIsNone(source.fetch_excerpt(url))

    @patch.object(source, "publisher_context", return_value=("A short paragraph.", None))
    def test_window_limit_and_recovery(self, fetch):
        url = "https://openai.com/news/story/"
        with patch.object(source, "monotonic", return_value=1) as clock:
            for _ in range(30):
                source.fetch_excerpt(url)
            with self.assertRaises(source.ExcerptBusy):
                source.fetch_excerpt(url)
            self.assertEqual(fetch.call_count, 30)
            clock.return_value = 61
            self.assertEqual(source.fetch_excerpt(url)["excerpt"], "A short paragraph.")
