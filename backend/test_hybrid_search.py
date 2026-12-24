"""Regression tests for the active hybrid_retrieval implementation."""
import unittest
from unittest.mock import Mock, patch
from hybrid_retrieval import extract_keywords, keyword_search, reciprocal_rank_fusion, retrieve_hybrid


class HybridTests(unittest.TestCase):
    def test_keywords_remove_generic_words_and_deduplicate(self):
        self.assertEqual(extract_keywords("Please explain NVIDIA CUDA CUDA"), ["nvidia", "cuda"])

    def test_keyword_search_requires_all_terms_as_parameter(self):
        cursor = Mock()
        cursor.fetchall.return_value = []
        keyword_search(cursor, "Explain NVIDIA CUDA")
        statement, parameters = cursor.execute.call_args.args
        self.assertIn("to_tsquery", statement)
        self.assertEqual(parameters[0], "nvidia & cuda")
        self.assertNotIn("nvidia", statement.lower())

    def test_relaxed_long_question_checks_coverage_and_preserves_parameters(self):
        cursor = Mock()
        cursor.fetchall.return_value = []
        keyword_search(cursor, "Explain NVIDIA CUDA architecture", relaxed=True)
        statement, parameters = cursor.execute.call_args.args
        self.assertIn("coverage DESC", statement)
        self.assertEqual(parameters[:3], ("nvidia | cuda | architecture", ["nvidia", "cuda", "architecture"], 2))
        self.assertNotIn("nvidia", statement.lower())

    def test_relaxed_short_question_does_not_weaken_matching(self):
        cursor = Mock()
        cursor.fetchall.return_value = []
        keyword_search(cursor, "NVIDIA CUDA", relaxed=True)
        self.assertEqual(cursor.execute.call_args.args[1][0], "nvidia & cuda")

    def test_no_keywords_skip_database(self):
        cursor = Mock()
        self.assertEqual(keyword_search(cursor, "what is it"), [])
        cursor.execute.assert_not_called()

    def test_fusion_rewards_agreement(self):
        semantic = [{"chunk_id": 1, "similarity": 0.8}, {"chunk_id": 2, "similarity": 0.7}]
        keyword = [{"chunk_id": 2, "keyword_score": 1}, {"chunk_id": 3, "keyword_score": 0.5}]
        ranked = reciprocal_rank_fusion(semantic, keyword)
        self.assertEqual(ranked[0]["chunk_id"], 2)
        self.assertEqual(ranked[0]["semantic_rank"], 2)
        self.assertEqual(ranked[0]["keyword_rank"], 1)

    def test_invalid_queries_rejected_before_connection(self):
        with patch("hybrid_retrieval.psycopg.connect") as db:
            with self.assertRaises(ValueError):
                retrieve_hybrid(" ")
            with self.assertRaises(ValueError):
                retrieve_hybrid("NVIDIA", limit=31)
            db.assert_not_called()


if __name__ == "__main__":
    unittest.main()
