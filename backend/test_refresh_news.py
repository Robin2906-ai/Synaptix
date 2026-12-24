import subprocess
import sys
import unittest
from unittest.mock import Mock
from refresh_news import run_cycle


class RefreshTests(unittest.TestCase):
    def test_preview_works_without_dependencies(self):
        result = subprocess.run([sys.executable, "-S", "refresh_news.py"],
                                capture_output=True, text=True, check=True)
        self.assertIn("Dry run", result.stdout)

    def test_cycle_injected_workers(self):
        collector, legacy, v2 = Mock(), Mock(), Mock()
        collector.return_value = {"new_articles": 1}
        legacy.return_value = {"processed": 1, "errors": 0}
        v2.return_value = {"processed": 1, "chunks": 2, "errors": 0}
        report = run_cycle(feed_limit=10, max_ai_calls=3, max_age_hours=72,
                           collector=collector, legacy_index=legacy, v2_index=v2)
        collector.assert_called_once_with(limit=10, max_ai_calls=3, max_age_hours=72)
        legacy.assert_called_once_with()
        v2.assert_called_once_with(apply=True, limit=100)
        self.assertEqual(report["v2_index"]["chunks"], 2)


if __name__ == "__main__":
    unittest.main()
