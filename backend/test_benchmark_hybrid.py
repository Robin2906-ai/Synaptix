import unittest
from benchmark_hybrid import ranking_metrics


class MetricTests(unittest.TestCase):
    def test_duplicate_articles_do_not_double_count(self):
        rows = [{"article_id": 1}, {"article_id": 1}, {"article_id": 2}]
        metrics = ranking_metrics(rows, [1, 3])
        self.assertEqual(metrics["precision_at_5"], 0.2)
        self.assertEqual(metrics["recall_at_5"], 0.5)
        self.assertEqual(metrics["mrr"], 1)

    def test_rejection_labels(self):
        self.assertEqual(ranking_metrics([], []), {"rejected": True})
        self.assertEqual(ranking_metrics([{"article_id": 1}], []), {"rejected": False})

    def test_no_hits(self):
        self.assertEqual(ranking_metrics([{"article_id": 2}], [1])["ndcg_at_5"], 0)


if __name__ == "__main__":
    unittest.main()
