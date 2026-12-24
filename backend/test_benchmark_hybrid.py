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

    def test_cutoff_is_five_distinct_articles(self):
        rows = [{"article_id": i} for i in range(1, 11)]
        metrics = ranking_metrics(rows, range(1, 11))
        self.assertEqual(metrics["precision_at_5"], 1.0)
        self.assertEqual(metrics["recall_at_5"], 0.5)
        self.assertEqual(metrics["ndcg_at_5"], 1.0)

    def test_relevant_article_after_cutoff_is_not_counted(self):
        rows = [{"article_id": i} for i in range(1, 7)]
        self.assertEqual(ranking_metrics(rows, [6])["mrr"], 0.0)

    def test_no_hits(self):
        self.assertEqual(ranking_metrics([{"article_id": 2}], [1])["ndcg_at_5"], 0)


if __name__ == "__main__":
    unittest.main()
