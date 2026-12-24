import unittest
from unittest.mock import Mock, patch
from optimized_research import run_optimized, bounded_queries, safe_local_sources
from query_router import route_query


def source():
    return {"number": 1, "article_id": 1, "title": "Synthetic", "url": "https://example.org/a",
            "source": "Example", "type": "database", "content": "Context"}


class OptimizedResearchTests(unittest.TestCase):
    def setUp(self):
        self.planner = Mock(return_value={"needs_web": True, "queries": ["q1", "q2", "q3", "q4", "q5"]})
        self.web = Mock(return_value=[source()])
        self.local = Mock(return_value=[source()])
        self.merge = Mock(side_effect=lambda web, local: web + local)
        self.generate = Mock(return_value="Answer")

    def run_engine(self, question):
        return run_optimized(question, planner=self.planner, web=self.web, merge=self.merge,
                             generate=self.generate, local=self.local)

    def test_quick_uses_one_generation_no_retrieval(self):
        _, sources, counters = self.run_engine("What is RAM?")
        self.planner.assert_not_called()
        self.web.assert_not_called()
        self.local.assert_not_called()
        self.generate.assert_called_once()
        self.assertEqual(self.generate.call_args.kwargs["max_completion_tokens"], 800)
        self.assertEqual(counters["route"], "quick")
        self.assertEqual(sources, [])

    def test_knowledge_with_local_evidence(self):
        _, sources, counters = self.run_engine("Explain CUDA architecture.")
        self.local.assert_called_once()
        self.planner.assert_not_called()
        self.web.assert_not_called()
        self.assertEqual(len(sources), 1)
        self.assertEqual(counters["route"], "knowledge")

    def test_insufficient_evidence_uses_planner_and_limited_web(self):
        self.local.return_value = []
        self.run_engine("Explain CUDA architecture.")
        self.planner.assert_called_once()
        self.web.assert_called_once_with(["q1", "q2"], max_sources=6, results_per_query=5)

    def test_research_route_bounds_queries(self):
        self.run_engine("Latest NVIDIA news today")
        self.web.assert_called_once_with(["q1", "q2"], max_sources=8, results_per_query=5)

    def test_deep_route_more_research(self):
        self.run_engine("What if NVIDIA acquires AMD?")
        self.web.assert_called_once_with(["q1", "q2", "q3", "q4"], max_sources=15, results_per_query=5)
        self.assertEqual(self.generate.call_args.kwargs["reasoning_effort"], "medium")

    def test_bad_planner_does_not_send_raw_question(self):
        self.planner.return_value = {"needs_web": True, "queries": ["private question"], "planner_failed": True}
        self.run_engine("Latest private question")
        self.web.assert_not_called()

    def test_query_deduplication(self):
        self.assertEqual(bounded_queries({"queries": [" a ", "a", "", 4, "b", "c"]}, "q", 2), ["a", "b"])

    def test_local_retrieval_errors_redacted(self):
        with patch("builtins.print") as log:
            result = safe_local_sources("private query", route_query("Explain GPU"),
                                        retrieve=Mock(side_effect=RuntimeError("private query")))
        self.assertEqual(result, [])
        self.assertNotIn("private query", str(log.call_args_list))

    def test_context_budget_and_numbering(self):
        self.local.return_value = [{**source(), "content": "x" * 10000}] * 10
        _, sources, _ = self.run_engine("Explain CUDA architecture")
        self.assertLessEqual(sum(len(s["content"]) for s in sources), 8000)
        self.assertEqual([s["number"] for s in sources], list(range(1, len(sources) + 1)))


if __name__ == "__main__":
    unittest.main()
