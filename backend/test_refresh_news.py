import subprocess
import sys
import unittest
from unittest.mock import Mock, patch
from refresh_news import run_cycle, diagnostic, preflight, RefreshPreflightError, verify_lock_connection


class RefreshTests(unittest.TestCase):
    def test_preview_works_without_dependencies(self):
        result = subprocess.run([sys.executable, "-S", "refresh_news.py"],
                                capture_output=True, text=True, check=True)
        self.assertIn("Dry run", result.stdout)

    def test_cycle_injected_workers(self):
        collector, legacy, v2, passages = Mock(), Mock(), Mock(), Mock()
        collector.return_value = {"new_articles": 1}
        legacy.return_value = {"processed": 1, "errors": 0}
        v2.return_value = {"processed": 1, "chunks": 2, "errors": 0}
        report = run_cycle(feed_limit=10, max_ai_calls=3, max_age_hours=72,
                           collector=collector, legacy_index=legacy, v2_index=v2, passage_index=passages)
        passages.assert_called_once_with(apply=True, limit=100)
        collector.assert_called_once_with(limit=10, max_ai_calls=3, max_age_hours=72)
        legacy.assert_called_once_with()
        v2.assert_called_once_with(apply=True, limit=100)
        self.assertEqual(report["v2_index"]["chunks"], 2)

    def test_diagnostics_do_not_call_provider_or_expose_secret(self):
        with (patch.dict("os.environ", {"OPENAI_API_KEY":"private-fixture", "SYNAPTIX_ENABLE_AUTO_REFRESH":"1"}),
              patch("openai_config.load_project_env"),
              patch("db_setup.setup_database", return_value={"ready":False}) as schema_check,
              patch("openai_config.get_openai_client") as llm):
            result = diagnostic()
        self.assertFalse(result["continuous_prerequisites_met"])
        self.assertNotIn("private-fixture", str(result))
        schema_check.assert_called_once_with(check=True, operational=True)
        llm.assert_not_called()

    def test_worker_refuses_to_start_on_missing_schema(self):
        with (patch.dict("os.environ", {"OPENAI_API_KEY":"fixture", "SYNAPTIX_ENABLE_AUTO_REFRESH":"1"}),
              patch("openai_config.load_project_env"),
              patch("db_setup.setup_database", return_value={"ready":False,"missing_columns":["synaptix_refresh_state.status"]})):
            with self.assertRaises(RefreshPreflightError):
                preflight(continuous=True, max_ai_calls=4)


if __name__ == "__main__":
    unittest.main()
