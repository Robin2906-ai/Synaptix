import json
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

from release_evaluation import CASES, run_cases, select_cases
from research_engine import measure_answer, collect_web_sources


class EvaluationTests(unittest.TestCase):
    def test_default_dry_run_no_imports_or_calls(self):
        result = subprocess.run([sys.executable, "-S", "release_evaluation.py"],
                                capture_output=True, text=True, check=True)
        self.assertIn('"mode": "dry-run"', result.stdout)
        self.assertIn('"tavily_enabled": false', result.stdout)

    def test_all_ids_unique_and_groups_represented(self):
        self.assertEqual(len({case[0] for case in CASES}), len(CASES))
        self.assertEqual(len({case[1] for case in CASES}), 7)
        with self.assertRaises(ValueError):
            select_cases("all", 11)
        with self.assertRaises(ValueError):
            select_cases("all", 2, ["bad"])
        with self.assertRaises(ValueError):
            select_cases("all", 1, ["T01", "T02"])
        with self.assertRaises(ValueError):
            select_cases("definition", 2, ["T01"])

    def test_alternates_strategy_order_and_web_off_by_default(self):
        cases = select_cases("definition", 2)
        measure = Mock(side_effect=lambda q, strategy, allow_web: {
            "strategy": strategy, "status": "ok", "total_tokens": 10, "elapsed_ms": 100
        })
        lines = []
        rows = run_cases(cases, ["baseline", "optimized"], apply=True, measure=measure, emit=lines.append)
        self.assertEqual([r["strategy"] for r in rows], ["baseline","optimized","optimized","baseline"])
        self.assertTrue(all(call.kwargs["allow_web"] is False for call in measure.call_args_list))
        self.assertNotIn(cases[0][2], "".join(lines))

    def test_dry_run_never_executes_injected_measure(self):
        measure = Mock(side_effect=AssertionError)
        run_cases(select_cases("all", 1), ["baseline"], measure=measure, emit=lambda x: None)
        measure.assert_not_called()

    def test_measure_reports_unresolved_citations_no_content(self):
        with patch("research_engine._answer_question", return_value=("private answer [Article 2]", [])) as run:
            metrics = measure_answer("private question", "baseline")
        self.assertEqual(metrics["status"], "ok")
        self.assertEqual(metrics["unresolved_citation_numbers"], 1)
        self.assertNotIn("private", json.dumps(metrics))
        self.assertFalse(run.call_args.kwargs["allow_web"])

    def test_stream_first_text_and_finished_status(self):
        events = [json.dumps({"type":"delta","text":"synthetic"}), json.dumps({"type":"done","answer":"synthetic", "sources":[]})]
        with patch("research_engine.stream_answer_events", return_value=iter(events)):
            metrics = measure_answer("synthetic", "stream")
        self.assertEqual(metrics["status"], "ok")
        self.assertGreaterEqual(metrics["first_text_ms"], 0)

    def test_review_template_is_unjudged_and_no_prompt_is_printed(self):
        from review_retrieval import review
        cases = select_cases("technical", 1)
        display = Mock()
        candidate = {"chunk_id":1, "article_id":2, "title":"Public fixture","content":"Public passage","reranker_score":3.0}
        result = review(cases, apply=True, retrieve=Mock(return_value=[candidate]),
                        rank=Mock(return_value=[candidate]), display=display)
        self.assertIsNone(result[0]["has_evidence"])
        self.assertIsNone(result[0]["candidates"][0]["relevant"])
        self.assertNotIn(cases[0][2], str(display.call_args_list))

    def test_extract_only_short_top_candidates(self):
        snippets = [{"url":"https://example.invalid/a","title":"A","score":1,"content":"x"*1500},
                    {"url":"https://example.invalid/b","title":"B","score":0.9,"content":"short"},
                    {"url":"https://example.invalid/c","title":"C","score":0.8,"content":"short"}]
        with patch("research_engine.search_web", return_value=snippets), patch("research_engine.scrape_websites", return_value=[{**snippets[1], "content":"enriched"}]) as scrape:
            result = collect_web_sources(["synthetic"], extract_limit=1)
        scrape.assert_called_once_with([snippets[1]])
        self.assertEqual(result[1]["content"], "enriched")
        self.assertEqual(result[2], snippets[2])


if __name__ == "__main__":
    unittest.main()
