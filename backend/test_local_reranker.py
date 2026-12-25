"""Offline unit tests. No model downloads, database connections or API calls."""

import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

import local_reranker as reranker


def chunk(chunk_id, article_id=None, count=100, content=None):
    return {
        "chunk_id": chunk_id,
        "article_id": chunk_id if article_id is None else article_id,
        "title": f"Test title {chunk_id}",
        "content": content if content is not None else f"Test passage {chunk_id}",
        "token_count": count,
        "rrf_score": 1 / (60 + chunk_id),
        "semantic_rank": chunk_id,
        "keyword_rank": None,
    }


class RerankerTests(unittest.TestCase):
    def model(self, scores):
        model = Mock()
        model.predict.return_value = scores
        return model

    def test_import_needs_no_external_packages(self):
        subprocess.run(
            [sys.executable, "-S", "-c",
             "import local_reranker; import sys; "
             "assert 'sentence_transformers' not in sys.modules; "
             "assert 'hybrid_retrieval' not in sys.modules"],
            check=True,
        )

    def test_ranks_with_query_and_title_and_preserves_input(self):
        candidates = [chunk(1), chunk(2), chunk(3)]
        model = self.model([-3, 5, 1])
        ranked = reranker.rerank_candidates("test query", candidates, model=model)
        self.assertEqual([r["chunk_id"] for r in ranked], [2, 3, 1])
        self.assertEqual([r["reranker_rank"] for r in ranked], [1, 2, 3])
        self.assertEqual(ranked[0]["rrf_score"], candidates[1]["rrf_score"])
        self.assertNotIn("reranker_score", candidates[1])
        model.predict.assert_called_once_with(
            [("test query", f"Test title {i}\nTest passage {i}") for i in (1, 2, 3)],
            batch_size=reranker.BATCH_SIZE, show_progress_bar=False,
        )

    def test_ties_preserve_rrf_order(self):
        rows = [chunk(3), chunk(1), chunk(2)]
        ranked = reranker.rerank_candidates("query", rows, model=self.model([2, 2, 2]))
        self.assertEqual([r["chunk_id"] for r in ranked], [3, 1, 2])

    def test_empty_candidates_do_not_load_model(self):
        with patch.object(reranker, "get_cross_encoder") as loader:
            self.assertEqual(reranker.rerank_candidates("query", []), [])
            loader.assert_not_called()

    def test_invalid_and_duplicate_candidates_are_ignored(self):
        rows = [chunk(1), chunk(1), chunk(2, count=0), chunk(3, content=" "), chunk(4)]
        ranked = reranker.rerank_candidates("query", rows, model=self.model([1, 2]))
        self.assertEqual([r["chunk_id"] for r in ranked], [4, 1])

    def test_candidate_count_is_bounded(self):
        rows = [chunk(i) for i in range(1, 42)]
        model = self.model(list(range(30)))
        ranked = reranker.rerank_candidates("query", rows, model=model)
        self.assertEqual(len(ranked), 30)
        self.assertEqual(len(model.predict.call_args.args[0]), 30)

    def test_invalid_score_count_raises(self):
        with self.assertRaises(ValueError):
            reranker.rerank_candidates("query", [chunk(1)], model=self.model([]))

    def test_nonfinite_score_raises(self):
        for score in [float("inf"), float("nan")]:
            with self.subTest(score=score), self.assertRaises(ValueError):
                reranker.rerank_candidates("query", [chunk(1)], model=self.model([score]))

    def test_selection_bounds_and_article_diversity(self):
        rows = [chunk(1, 1, 60), chunk(2, 1, 60), chunk(3, 2, 90), chunk(4, 3, 40)]
        chosen = reranker.select_context(rows, limit=3, token_budget=100, max_per_article=1)
        self.assertEqual([r["chunk_id"] for r in chosen], [1, 4])

    def test_duplicate_passage_is_removed(self):
        rows = [chunk(1, content="Same text"), chunk(2, content=" same  TEXT "), chunk(3)]
        chosen = reranker.select_context(rows)
        self.assertEqual([r["chunk_id"] for r in chosen], [1, 3])

    def test_end_to_end_mocked_retrieval(self):
        retriever = Mock(return_value=[chunk(1), chunk(2), chunk(3)])
        model = self.model([-1, 8, 2])
        selected = reranker.retrieve_reranked(
            " query ", limit=2, candidate_limit=3, model=model, retriever=retriever,
        )
        retriever.assert_called_once_with("query", limit=3)
        self.assertEqual([r["chunk_id"] for r in selected], [2, 3])

    def test_no_work_if_budget_zero(self):
        retriever = Mock()
        model = Mock()
        self.assertEqual(reranker.retrieve_reranked(
            "query", token_budget=0, retriever=retriever, model=model
        ), [])
        retriever.assert_not_called()
        model.predict.assert_not_called()

    def test_validation_precedes_retrieval(self):
        retriever = Mock()
        for question, kwargs in [
            (" ", {}), ("query", {"candidate_limit": 31}),
            ("query", {"limit": 5, "candidate_limit": 2}),
            ("query", {"token_budget": -1}),
            ("query", {"max_per_article": 0}),
        ]:
            with self.subTest(question=question, kwargs=kwargs), self.assertRaises(ValueError):
                reranker.retrieve_reranked(question, retriever=retriever, **kwargs)
        retriever.assert_not_called()

    def test_no_query_or_passage_logging(self):
        with patch("builtins.print") as print_mock:
            reranker.retrieve_reranked(
                "private test query", model=self.model([1]),
                retriever=Mock(return_value=[chunk(1)]),
            )
            print_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
