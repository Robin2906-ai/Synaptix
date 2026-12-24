import unittest
from unittest.mock import Mock, patch
from evidence_validator import validate_evidence, retrieve_validated, article_sources
from test_local_reranker import chunk


def scored(id, score, *, article_id=None, count=100):
    return {**chunk(id, article_id=article_id, count=count),
            "reranker_score": score, "url": f"https://example.org/{article_id or id}"}


class EvidenceTests(unittest.TestCase):
    def test_observed_q05_score_pattern(self):
        decision = validate_evidence([scored(103, 7.6787),
                                      scored(19, -4.1145), scored(43, -8.5305)])
        self.assertEqual([c["chunk_id"] for c in decision.chunks], [103])
        self.assertFalse(decision.needs_research)
        self.assertEqual(decision.passing_count, 1)

    def test_empty_and_weak_evidence(self):
        for rows, reason in [([], "no_valid_candidates"),
                             ([scored(1, 2.9)], "weak_top_candidate")]:
            result = validate_evidence(rows)
            self.assertTrue(result.needs_research)
            self.assertEqual(result.reason, reason)

    def test_invalid_scores(self):
        result = validate_evidence([scored(1, float("nan")), scored(2, float("inf"))])
        self.assertTrue(result.needs_research)

    def test_budget_and_article_cap(self):
        result = validate_evidence([scored(1, 5, article_id=1),
                                    scored(2, 4, article_id=1),
                                    scored(3, 3, article_id=2)],
                                   token_budget=200, max_per_article=1)
        self.assertEqual([c["chunk_id"] for c in result.chunks], [1, 3])
        self.assertEqual(result.context_tokens, 200)

    def test_budget_can_reject_all(self):
        self.assertTrue(validate_evidence([scored(1, 10)], token_budget=1).needs_research)

    def test_threshold_validation(self):
        for kwargs in [{"min_top_score": 1}, {"min_chunk_score": float("nan")}]:
            with self.assertRaises(ValueError):
                validate_evidence([], **kwargs)

    def test_source_grouping_preserves_citations(self):
        decision = validate_evidence([scored(1, 8, article_id=7), scored(2, 5, article_id=7)])
        sources = article_sources(decision)
        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0]["chunk_ids"], [1, 2])
        self.assertIn("Test passage 2", sources[0]["content"])

    def test_bad_url_not_used(self):
        row = scored(1, 8)
        row["url"] = "javascript:alert(1)"
        self.assertEqual(article_sources(validate_evidence([row])), [])

    def test_injected_retriever_no_logging(self):
        retriever = Mock(return_value=[chunk(1), chunk(2)])
        model = Mock()
        model.predict.return_value = [5, -2]
        with patch("builtins.print") as log:
            result = retrieve_validated("private query", retriever=retriever, model=model)
        self.assertEqual(len(result.chunks), 1)
        log.assert_not_called()


if __name__ == "__main__":
    unittest.main()
