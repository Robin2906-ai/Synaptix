import unittest
from unittest.mock import MagicMock
from refresh_status import cycle_status, read_status


class RefreshStatusTests(unittest.TestCase):
    def test_partial_failures_report_degraded(self):
        self.assertEqual(cycle_status({"collection":{"feed_errors":1}}), "degraded")
        self.assertEqual(cycle_status({"v2_index":{"errors":1}}), "degraded")
        self.assertEqual(cycle_status({"collection":{"new_articles":1}}), "ok")

    def test_read_only_status_without_worker_table(self):
        conn = MagicMock()
        cur = conn.cursor.return_value.__enter__.return_value
        cur.fetchone.side_effect = [(None, 0), (None,)]
        value = read_status(conn)
        self.assertEqual(value["worker_status"], "not_configured")
        self.assertEqual(value["indexed_last_24h"], 0)
        self.assertTrue(conn.read_only)
        self.assertTrue(all("INSERT" not in str(c) and "UPDATE" not in str(c) for c in cur.execute.call_args_list))


if __name__ == "__main__":
    unittest.main()
