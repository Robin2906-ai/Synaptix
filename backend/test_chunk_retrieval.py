
import unittest
from unittest.mock import patch

from chunk_retrieval import (
    select_chunks,
    retrieve_chunks,
    normalize_content
)


def make_chunk(
    chunk_id,
    article_id,
    similarity,
    tokens=150,
    content=None
):
    return {
        "chunk_id": chunk_id,
        "article_id": article_id,
        "chunk_index": 0,
        "title": f"Article {article_id}",
        "source": "Test Source",
        "url": "https://example.com",
        "category": "Technology",
        "content": content or f"Content {chunk_id}",
        "token_count": tokens,
        "distance": 1.0 - similarity
    }


class TestChunkRetrieval(unittest.TestCase):

    def test_empty_candidates(self):
        self.assertEqual(select_chunks([]), [])

    def test_relevant_chunks(self):
        candidates = [
            make_chunk(1, 1, 0.85),
            make_chunk(2, 2, 0.75),
            make_chunk(3, 3, 0.65)
        ]

        results = select_chunks(candidates)

        self.assertEqual(len(results), 3)

    def test_weak_evidence(self):
        candidates = [
            make_chunk(1, 1, 0.42),
            make_chunk(2, 2, 0.35),
            make_chunk(3, 3, 0.30)
        ]

        self.assertEqual(
            select_chunks(candidates), []
        )

    def test_adaptive_filtering(self):
        candidates = [
            make_chunk(52, 130, 0.8249, 200),
            make_chunk(53, 130, 0.8224, 120),
            make_chunk(82, 423, 0.6118, 186),
            make_chunk(24, 28, 0.3944, 200),
            make_chunk(144, 482, 0.3838, 200)
        ]

        results = select_chunks(candidates)

        self.assertEqual(len(results), 3)

        self.assertEqual(
            sum(x["token_count"] for x in results),
            506
        )

    def test_duplicate_removal(self):
        candidates = [
            make_chunk(
                1, 1, 0.90,
                content="Same content"
            ),
            make_chunk(
                2, 2, 0.85,
                content=" SAME   CONTENT "
            )
        ]

        self.assertEqual(
            len(select_chunks(candidates)), 1
        )

    def test_article_diversity(self):
        candidates = [
            make_chunk(1, 10, 0.90),
            make_chunk(2, 10, 0.85),
            make_chunk(3, 10, 0.80),
            make_chunk(4, 20, 0.75)
        ]

        results = select_chunks(
            candidates,
            max_per_article=2
        )

        self.assertEqual(len(results), 3)

        self.assertEqual(
            sum(x["article_id"] == 10 for x in results),
            2
        )

    def test_token_budget(self):
        candidates = [
            make_chunk(1, 1, 0.90, 200),
            make_chunk(2, 2, 0.85, 200),
            make_chunk(3, 3, 0.80, 200)
        ]

        results = select_chunks(
            candidates,
            token_budget=400
        )

        self.assertEqual(len(results), 2)

        self.assertLessEqual(
            sum(x["token_count"] for x in results),
            400
        )

    def test_result_limit(self):
        candidates = [
            make_chunk(i, i, 0.85)
            for i in range(10)
        ]

        results = select_chunks(
            candidates, limit=3
        )

        self.assertEqual(len(results), 3)

    def test_ranking_order(self):
        candidates = [
            make_chunk(1, 1, 0.65),
            make_chunk(2, 2, 0.90),
            make_chunk(3, 3, 0.80)
        ]

        results = select_chunks(candidates)

        self.assertEqual(
            results[0]["chunk_id"], 2
        )

    def test_normalization(self):
        self.assertEqual(
            normalize_content("  HELLO   World "),
            "hello world"
        )

    def test_empty_question(self):
        with self.assertRaises(ValueError):
            retrieve_chunks("")

    def test_invalid_question(self):
        with self.assertRaises(TypeError):
            retrieve_chunks(None)

    def test_invalid_limit(self):
        with self.assertRaises(ValueError):
            retrieve_chunks("Test", limit=100)

    def test_invalid_threshold(self):
        with self.assertRaises(ValueError):
            retrieve_chunks(
                "Test", min_similarity=1.5
            )

    def test_invalid_budget(self):
        with self.assertRaises(ValueError):
            retrieve_chunks(
                "Test", token_budget=-1
            )

    @patch("chunk_retrieval.fetch_candidates")
    def test_zero_limit(self, mock_fetch):
        results = retrieve_chunks(
            "Test", limit=0
        )

        self.assertEqual(results, [])
        mock_fetch.assert_not_called()

    @patch("chunk_retrieval.fetch_candidates")
    def test_zero_budget(self, mock_fetch):
        results = retrieve_chunks(
            "Test", token_budget=0
        )

        self.assertEqual(results, [])
        mock_fetch.assert_not_called()

    @patch("chunk_retrieval.fetch_candidates")
    def test_mocked_retrieval(self, mock_fetch):
        mock_fetch.return_value = [
            make_chunk(1, 1, 0.90),
            make_chunk(2, 2, 0.80)
        ]

        results = retrieve_chunks(
            "Explain GPU architecture"
        )

        self.assertEqual(len(results), 2)
        mock_fetch.assert_called_once()

    def test_invalid_candidates(self):
        invalid = make_chunk(1, 1, 0.90)
        invalid["distance"] = float("nan")

        self.assertEqual(
            select_chunks([invalid]), []
        )


if __name__ == "__main__":
    unittest.main()
