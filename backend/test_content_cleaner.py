
import unittest

from content_cleaner import (
    clean_text,
    build_clean_article
)


class TestContentCleaner(unittest.TestCase):

    def test_empty_text(self):
        self.assertEqual(clean_text(""), "")

    def test_none(self):
        self.assertEqual(clean_text(None), "")

    def test_invalid_input(self):
        with self.assertRaises(TypeError):
            clean_text(123)

    def test_html_removal(self):
        result = clean_text(
            "<p>Hello <b>World</b></p>",
            parse_html=True
        )
        self.assertEqual(result, "Hello World")

    def test_script_removal(self):
        result = clean_text(
            "<script>alert(1)</script><p>AI</p>",
            parse_html=True
        )
        self.assertEqual(result, "AI")

    def test_style_removal(self):
        result = clean_text(
            "<style>body{color:red}</style><p>GPU</p>",
            parse_html=True
        )
        self.assertEqual(result, "GPU")

    def test_html_entities(self):
        self.assertEqual(
            clean_text("AI &amp; ML"),
            "AI & ML"
        )

    def test_article_url_metadata(self):
        result = clean_text(
            "Article URL: https://example.com\n"
            "GPU architecture"
        )
        self.assertEqual(result, "GPU architecture")

    def test_comments_url(self):
        result = clean_text(
            "Comments URL: https://example.com\n"
            "CUDA architecture"
        )
        self.assertEqual(result, "CUDA architecture")

    def test_points_metadata(self):
        self.assertEqual(
            clean_text("Points: 150\nGPU"),
            "GPU"
        )

    def test_comments_metadata(self):
        self.assertEqual(
            clean_text("# Comments: 47\nGPU"),
            "GPU"
        )

    def test_url_removal(self):
        self.assertEqual(
            clean_text(
                "Visit https://example.com",
                remove_urls=True
            ),
            "Visit"
        )

    def test_url_preservation(self):
        self.assertEqual(
            clean_text("https://example.com"),
            "https://example.com"
        )

    def test_whitespace(self):
        self.assertEqual(
            clean_text("  Hello    World  "),
            "Hello World"
        )

    def test_duplicate_lines(self):
        self.assertEqual(
            clean_text("GPU\nGPU\nCPU"),
            "GPU\nCPU"
        )

    def test_technical_terms(self):
        text = "C++ CUDA GPT-6 H.264 Wi-Fi 7"
        self.assertEqual(clean_text(text), text)

    def test_mathematical_symbols(self):
        text = "x < y and y > z; accuracy ≥ 95%"
        self.assertEqual(clean_text(text), text)

    def test_programming_syntax(self):
        text = "vector<int> values; x += 1"
        self.assertEqual(clean_text(text), text)

    def test_invisible_characters(self):
        self.assertEqual(
            clean_text("GP\u200bU"),
            "GPU"
        )

    def test_article_builder(self):
        result = build_clean_article(
            title="GPU Architecture",
            description="<p>Parallel computing</p>",
            ai_summary="GPUs process data in parallel."
        )

        self.assertIn(
            "Title: GPU Architecture",
            result
        )

        self.assertIn(
            "Description: Parallel computing",
            result
        )

        self.assertIn(
            "Summary: GPUs process data in parallel.",
            result
        )

    def test_duplicate_article_fields(self):
        result = build_clean_article(
            description="GPU architecture",
            ai_summary="GPU architecture"
        )

        self.assertEqual(
            result.count("GPU architecture"),
            1
        )

    def test_empty_article(self):
        self.assertEqual(build_clean_article(), "")


if __name__ == "__main__":
    unittest.main()
