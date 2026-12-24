
import unittest

from query_router import route_query, Route


class TestQueryRouter(unittest.TestCase):

    def test_quick(self):
        questions = [
            "What is RAM?",
            "What is a neural network?",
            "Define machine learning.",
            "What does CPU stand for?",
            "What is Python?",
        ]

        for question in questions:
            with self.subTest(question=question):
                self.assertEqual(
                    route_query(question).route,
                    Route.QUICK
                )

    def test_knowledge(self):
        questions = [
            "Explain CUDA architecture.",
            "How does a GPU work?",
            "Explain transformer internals.",
            "Explain the K-means algorithm.",
            "How does RAG work?",
        ]

        for question in questions:
            with self.subTest(question=question):
                self.assertEqual(
                    route_query(question).route,
                    Route.KNOWLEDGE
                )

    def test_research(self):
        questions = [
            "Latest NVIDIA announcements",
            "What is new in AI?",
            "What is the current CUDA version?",
            "What happened in AI today?",
            "Compare GPT and Gemini.",
            "Current NVIDIA stock price",
            "What is new in AI in 2026?",
        ]

        for question in questions:
            with self.subTest(question=question):
                self.assertEqual(
                    route_query(question).route,
                    Route.RESEARCH
                )

    def test_deep(self):
        questions = [
            "What if NVIDIA acquires AMD?",
            "Predict the future of AI.",
            "Forecast the semiconductor market.",
            "Comprehensive analysis of OpenAI",
            "Hypothetical AI market scenario",
        ]

        for question in questions:
            with self.subTest(question=question):
                self.assertEqual(
                    route_query(question).route,
                    Route.DEEP
                )

    def test_empty_question(self):
        with self.assertRaises(ValueError):
            route_query("")

    def test_invalid_input(self):
        with self.assertRaises(TypeError):
            route_query(None)

    def test_ambiguous_question(self):
        self.assertEqual(
            route_query("Tell me about NVIDIA").route,
            Route.RESEARCH
        )

    def test_quick_budget(self):
        config = route_query("What is RAM?")
        self.assertEqual(config.database_chunks, 0)
        self.assertEqual(config.web_results, 0)


if __name__ == "__main__":
    unittest.main()
