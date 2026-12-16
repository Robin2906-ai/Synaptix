
import re
import unittest

from unittest.mock import patch

from chunking_engine import chunk_text


class MockTokenizer:

    def __call__(self, text, **kwargs):

        matches = list(re.finditer(r"\S+", text))

        return {
            "offset_mapping": [
                (m.start(), m.end())
                for m in matches
            ]
        }

    def encode(self, text, **kwargs):
        return list(range(len(text.split())))


class TestChunkingEngine(unittest.TestCase):

    def setUp(self):

        self.patcher = patch(
            "chunking_engine.get_tokenizer",
            return_value=MockTokenizer()
        )

        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_empty_text(self):
        self.assertEqual(chunk_text(""), [])

    def test_whitespace(self):
        self.assertEqual(chunk_text("   "), [])

    def test_invalid_input(self):
        with self.assertRaises(TypeError):
            chunk_text(None)

    def test_invalid_chunk_size(self):
        with self.assertRaises(ValueError):
            chunk_text("Hello", chunk_size=300)

    def test_invalid_overlap(self):
        with self.assertRaises(ValueError):
            chunk_text(
                "Hello",
                chunk_size=10,
                overlap=10
            )

    def test_original_text_preserved(self):

        text = "NVIDIA CUDA C++ GPT-6 Luna."

        result = chunk_text(text)

        self.assertEqual(
            result[0]["content"],
            text
        )

    def test_punctuation_preserved(self):

        text = "GPU: fast. CPU: flexible."

        self.assertEqual(
            chunk_text(text)[0]["content"],
            text
        )

    def test_chunk_size(self):

        text = " ".join(
            f"word{i}" for i in range(500)
        )

        results = chunk_text(text)

        self.assertTrue(
            all(
                c["token_count"] <= 200
                for c in results
            )
        )

    def test_overlap(self):

        text = "one two three four five six"

        results = chunk_text(
            text,
            chunk_size=4,
            overlap=2
        )

        self.assertEqual(
            results[0]["content"],
            "one two three four"
        )

        self.assertEqual(
            results[1]["content"],
            "three four five six"
        )

    def test_sequential_indexes(self):

        results = chunk_text(
            " ".join(["GPU"] * 500)
        )

        self.assertEqual(
            [c["chunk_index"] for c in results],
            list(range(len(results)))
        )

    def test_token_count(self):

        result = chunk_text("GPU CPU RAM")

        self.assertEqual(
            result[0]["token_count"], 3
        )

    def test_single_chunk(self):

        results = chunk_text(
            "NVIDIA develops GPUs."
        )

        self.assertEqual(len(results), 1)


if __name__ == "__main__":
    unittest.main()
