import importlib
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

import ai_analyzer
import api
import clean_companies
import company_intelligence
import openai_config
import rag_engine
import research_engine
import web_search
import what_if_engine


BACKEND_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BACKEND_DIR.parent
ROOT_DIR = FRONTEND_DIR.parent


def make_mock_response(
    content,
    prompt_tokens=100,
    completion_tokens=40,
    cached_tokens=20,
    reasoning_tokens=10,
):
    usage_data = {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "prompt_tokens_details": {"cached_tokens": cached_tokens},
        "completion_tokens_details": {"reasoning_tokens": reasoning_tokens},
    }
    usage = SimpleNamespace(model_dump=lambda: usage_data)
    choice = SimpleNamespace(message=SimpleNamespace(content=content))
    return SimpleNamespace(choices=[choice], usage=usage)


class ImportSafetyTests(unittest.TestCase):
    def test_all_backend_modules_import_without_network_api_or_db_side_effects(self):
        module_names = [
            "ai_analyzer",
            "api",
            "backfill_articles",
            "chunk_embeddings",
            "chunking_engine",
            "clean_companies",
            "company_intelligence",
            "generate_embeddings",
            "local_embeddings",
            "news_collector",
            "normalize_companies",
            "openai_config",
            "rag_engine",
            "research_engine",
            "semantic_search",
            "web_scraper",
            "web_search",
            "what_if_engine",
            "hybrid_retrieval",
            "local_reranker",
            "evidence_validator",
            "benchmark_hybrid",
            "optimized_research",
            "chat_stream",
            "refresh_news",
            "update_chunk_index",
            "query_router",
            "durable_chat_guard",
            "refresh_budget",
            "release_evaluation",
        ]
        fail_db = MagicMock(side_effect=AssertionError("DB connect called on import"))
        fail_openai = MagicMock(side_effect=AssertionError("OpenAI called on import"))
        fail_tavily = MagicMock(side_effect=AssertionError("Tavily called on import"))
        fail_feed = MagicMock(side_effect=AssertionError("RSS fetch called on import"))
        fail_st = MagicMock(side_effect=AssertionError("SentenceTransformer called on import"))
        fail_tok = MagicMock(side_effect=AssertionError("AutoTokenizer called on import"))

        saved = {name: sys.modules.pop(name) for name in list(sys.modules) if name in module_names}
        try:
            with (
                patch("psycopg.connect", fail_db),
                patch("openai.OpenAI", fail_openai),
                patch("tavily.TavilyClient", fail_tavily),
                patch("feedparser.parse", fail_feed),
                patch("sentence_transformers.SentenceTransformer", fail_st),
                patch("transformers.AutoTokenizer.from_pretrained", fail_tok),
            ):
                for name in module_names:
                    mod = importlib.import_module(name)
                    self.assertTrue(
                        str(mod.__file__).startswith(str(BACKEND_DIR)),
                        f"{name} imported from unexpected location: {mod.__file__}",
                    )
        finally:
            for name in module_names:
                sys.modules.pop(name, None)
            sys.modules.update(saved)


class OpenAIConfigTests(unittest.TestCase):
    def test_flat_container_root_is_supported(self):
        self.assertEqual(openai_config.resolve_project_root("/app/openai_config.py"), Path("/app"))
        self.assertEqual(openai_config.resolve_project_root("/project/technews-frontend/backend/openai_config.py"), Path("/project"))

    def test_root_env_path_resolution_independent_of_cwd(self):
        self.assertEqual(openai_config.ROOT_ENV_PATH, ROOT_DIR / ".env")
        orig_cwd = os.getcwd()
        try:
            os.chdir("/tmp")
            openai_config.load_project_env()
            self.assertEqual(openai_config.get_openai_model(), "gpt-6-luna")
        finally:
            os.chdir(orig_cwd)

    def test_default_and_env_model_resolution(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(openai_config.get_openai_model(), "gpt-6-luna")
        with patch.dict(os.environ, {"OPENAI_MODEL": "openai/gpt-6-luna"}, clear=True):
            self.assertEqual(openai_config.get_openai_model(), "gpt-6-luna")

    def test_missing_api_key_raises(self):
        with (
            patch.object(openai_config, "load_project_env"),
            patch.dict(os.environ, {}, clear=True),
        ):
            with self.assertRaises(ValueError):
                openai_config.get_openai_client()

    def test_token_usage_and_cost_calculation(self):
        resp = make_mock_response(
            "ok",
            prompt_tokens=1000,
            completion_tokens=500,
            cached_tokens=200,
            reasoning_tokens=50,
        )
        usage = openai_config.extract_token_usage(resp)
        self.assertEqual(
            usage,
            {
                "input": 1000,
                "cached_input": 200,
                "output": 500,
                "reasoning": 50,
                "total": 1500,
            },
        )
        cost = openai_config.estimate_cost_usd(
            "gpt-6-luna",
            usage["input"],
            usage["output"],
            usage["cached_input"],
        )
        self.assertEqual(cost, 0.000332)
        self.assertIsNone(
            openai_config.estimate_cost_usd("unknown-model", 100, 50, 0)
        )


class GenerativeModulesMockTests(unittest.TestCase):
    def _assert_luna_compatible(self, kwargs):
        self.assertEqual(kwargs["model"], "gpt-6-luna")
        self.assertIn("max_completion_tokens", kwargs)
        self.assertNotIn("max_tokens", kwargs)
        self.assertNotIn("temperature", kwargs)
        self.assertNotIn("extra_body", kwargs)

    def test_ai_analyzer(self):
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = make_mock_response(
            '{"is_tech": true, "category": "AI", "companies": ["NVIDIA"], '
            '"technologies": ["GPU"], "importance": 8, "summary": "S", '
            '"beginner_explanation": "B", "why_it_matters": "W"}'
        )
        with patch.object(ai_analyzer, "client", mock_client):
            result = ai_analyzer.analyze_article("Title", "Desc")
        self.assertTrue(result["is_tech"])
        kwargs = mock_client.chat.completions.create.call_args.kwargs
        self.assertIs(kwargs["store"], False)
        self._assert_luna_compatible(kwargs)
        self.assertEqual(kwargs["max_completion_tokens"], 1000)
        self.assertEqual(kwargs["reasoning_effort"], "low")
        self.assertEqual(kwargs["response_format"], {"type": "json_object"})

    def test_clean_companies_function_with_mocks(self):
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = make_mock_response(
            '{"canonical_name": "Anthropic"}'
        )
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [(1, "Anthropics")]
        mock_cursor.fetchone.return_value = None
        mock_conn = MagicMock()
        mock_conn.cursor.return_value = mock_cursor

        with (
            patch.object(clean_companies, "client", mock_client),
            patch("clean_companies.psycopg.connect", return_value=mock_conn),
        ):
            clean_companies.clean_companies()

        kwargs = mock_client.chat.completions.create.call_args.kwargs
        self.assertIs(kwargs["store"], False)
        self._assert_luna_compatible(kwargs)
        self.assertEqual(kwargs["max_completion_tokens"], 300)
        self.assertEqual(kwargs["reasoning_effort"], "low")
        self.assertEqual(kwargs["response_format"], {"type": "json_object"})
        mock_conn.commit.assert_called_once()
        mock_conn.close.assert_called_once()

    def test_company_intelligence(self):
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = make_mock_response(
            "Company briefing [Article 1]."
        )
        with patch.object(company_intelligence, "client", mock_client):
            result = company_intelligence.generate_company_intelligence(
                "NVIDIA", "ARTICLE 1"
            )
        self.assertIn("Company briefing", result)
        kwargs = mock_client.chat.completions.create.call_args.kwargs
        self.assertIs(kwargs["store"], False)
        self._assert_luna_compatible(kwargs)
        self.assertEqual(kwargs["max_completion_tokens"], 1600)

    def test_rag_engine(self):
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = make_mock_response(
            "Grounded answer [Article 1]."
        )
        with patch.object(rag_engine, "client", mock_client):
            result = rag_engine.generate_answer("What is CUDA?", "ARTICLE 1")
        self.assertIn("Grounded answer", result)
        kwargs = mock_client.chat.completions.create.call_args.kwargs
        self.assertIs(kwargs["store"], False)
        self._assert_luna_compatible(kwargs)
        self.assertEqual(kwargs["max_completion_tokens"], 1200)

    def test_what_if_engine(self):
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = make_mock_response(
            "Scenario analysis [Article 1]."
        )
        with patch.object(what_if_engine, "client", mock_client):
            result = what_if_engine.generate_what_if_analysis(
                "What if chips double?", "ARTICLE 1"
            )
        self.assertIn("Scenario analysis", result)
        kwargs = mock_client.chat.completions.create.call_args.kwargs
        self.assertIs(kwargs["store"], False)
        self._assert_luna_compatible(kwargs)
        self.assertEqual(kwargs["max_completion_tokens"], 1800)


class ResearchPrivacyAndBenchmarkTests(unittest.TestCase):
    def _mock_research_calls(self):
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = [
            make_mock_response(
                '{"needs_web": true, "queries": ["sensitive search query"]}',
                prompt_tokens=100,
                completion_tokens=20,
                cached_tokens=0,
                reasoning_tokens=5,
            ),
            make_mock_response(
                "Private answer citing [Article 1].",
                prompt_tokens=200,
                completion_tokens=30,
                cached_tokens=100,
                reasoning_tokens=0,
            ),
        ]
        fake_db_row = (
            1,
            "Sample Article",
            "TechSource",
            "https://example.com/a1",
            "AI",
            9,
            "Summary",
            "Explanation",
            "Importance",
            0.12,
        )
        return mock_client, [fake_db_row]

    def test_production_mode_disables_benchmark_and_redacts_logs(self):
        mock_client, fake_db_rows = self._mock_research_calls()
        fake_web = [
            {
                "title": "Web Title",
                "url": "https://example.org/w1",
                "content": "Web content",
                "score": 0.9,
            }
        ]
        with (
            patch.dict(os.environ, {"ENABLE_RESEARCH_BENCHMARK": "0", "SYNAPTIX_EXPERIMENTAL_RESEARCH": "0"}),
            patch.object(research_engine, "client", mock_client),
            patch.object(research_engine, "retrieve_articles", return_value=fake_db_rows),
            patch.object(research_engine, "search_web", return_value=fake_web),
            patch.object(research_engine, "scrape_websites", return_value=fake_web),
            patch("builtins.print") as mock_print,
        ):
            answer, sources = research_engine.answer_question(
                "Secret private user question"
            )

        self.assertEqual(answer, "Private answer citing [Article 1].")
        self.assertEqual(len(sources), 1)
        printed = "\n".join(
            " ".join(str(a) for a in c.args) for c in mock_print.call_args_list
        )
        self.assertNotIn("Secret private user question", printed)
        self.assertNotIn("sensitive search query", printed)
        self.assertNotIn("BENCHMARK", printed)

    def test_opt_in_benchmark_mode_records_without_logging_question(self):
        mock_client, fake_db_rows = self._mock_research_calls()
        with (
            patch.dict(os.environ, {"SYNAPTIX_EXPERIMENTAL_RESEARCH": "0"}),
            patch.object(research_engine, "client", mock_client),
            patch.object(research_engine, "retrieve_articles", return_value=fake_db_rows),
            patch.object(research_engine, "search_web", return_value=[]),
            patch.object(research_engine, "scrape_websites", return_value=[]),
            patch("builtins.print") as mock_print,
        ):
            answer, _ = research_engine.answer_question(
                "Secret private user question",
                benchmark=True,
                save_benchmark=False,
            )

        self.assertEqual(answer, "Private answer citing [Article 1].")
        printed = "\n".join(
            " ".join(str(a) for a in c.args) for c in mock_print.call_args_list
        )
        self.assertIn("BENCHMARK", printed)
        self.assertIn("[redacted:28chars]", printed)
        self.assertNotIn("Secret private user question", printed)
        self.assertNotIn("sensitive search query", printed)

    def test_web_search_does_not_print_query(self):
        mock_tavily = MagicMock()
        mock_tavily.search.return_value = {"results": []}
        with (
            patch.object(web_search, "get_client", return_value=mock_tavily),
            patch("builtins.print") as mock_print,
        ):
            web_search.search_web("private query term")
        printed = "\n".join(
            " ".join(str(a) for a in c.args) for c in mock_print.call_args_list
        )
        self.assertNotIn("private query term", printed)


class ApiAndStaticChecksTests(unittest.TestCase):
    def test_api_endpoints_and_error_sanitization(self):
        client = TestClient(api.app)

        r_root = client.get("/")
        self.assertEqual(r_root.status_code, 200)
        self.assertEqual(r_root.json()["status"], "online")

        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [
            (
                1,
                "Title",
                "Source",
                "https://example.com",
                "AI",
                ["NVIDIA"],
                ["GPU"],
                9,
                "Summary",
                "Beginner",
                "Why",
                None,
            )
        ]
        mock_conn = MagicMock()
        mock_conn.cursor.return_value = mock_cursor

        with patch.object(api, "get_connection", return_value=mock_conn):
            r_articles = client.get("/articles?limit=1")
        self.assertEqual(r_articles.status_code, 200)
        self.assertEqual(r_articles.json()["count"], 1)

        with patch.object(api, "answer_question", return_value=("Mocked answer", [])):
            r_chat = client.post("/chat", json={"question": "Hello"})
        self.assertEqual(r_chat.status_code, 200)
        self.assertEqual(r_chat.json(), {"answer": ["Mocked answer", []]})

        with (
            patch.object(
                api,
                "answer_question",
                side_effect=RuntimeError("secret exception detail https://api.secret"),
            ),
            patch("builtins.print") as mock_print,
        ):
            r_err = client.post("/chat", json={"question": "Hello"})
        self.assertEqual(r_err.status_code, 200)
        body = r_err.json()
        self.assertNotIn("secret exception detail", str(body))
        printed = "\n".join(
            " ".join(str(a) for a in c.args) for c in mock_print.call_args_list
        )
        self.assertNotIn("secret exception detail", printed)

    def test_no_legacy_models_openrouter_or_response_console_logging(self):
        active_files = [
            BACKEND_DIR / "openai_config.py",
            BACKEND_DIR / "research_engine.py",
            BACKEND_DIR / "ai_analyzer.py",
            BACKEND_DIR / "clean_companies.py",
            BACKEND_DIR / "company_intelligence.py",
            BACKEND_DIR / "rag_engine.py",
            BACKEND_DIR / "what_if_engine.py",
            BACKEND_DIR / "scripts" / "check_openai_api.py",
        ]
        forbidden = [
            "OPENROUTER",
            "openrouter.ai",
            "gpt-4.1-mini",
            "gpt-5-mini",
            "RESEARCH_MODEL",
            "extra_body",
            "max_tokens=",
        ]
        for path in active_files:
            text = path.read_text(encoding="utf-8")
            for token in forbidden:
                self.assertNotIn(
                    token,
                    text,
                    f"Forbidden token {token!r} found in {path}",
                )
            if path.name != "openai_config.py":
                self.assertIn(
                    "OPENAI_MODEL",
                    text,
                    f"Missing OPENAI_MODEL in {path}",
                )

        chatbox_text = (FRONTEND_DIR / "components" / "ChatBox.tsx").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("CHAT RESPONSE:", chatbox_text)


if __name__ == "__main__":
    unittest.main()
