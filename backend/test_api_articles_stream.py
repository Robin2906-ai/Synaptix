import os
import unittest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
import api
from chat_stream import event
from types import SimpleNamespace
import research_engine
from query_router import route_query


ROW = (1, "Test article", "Example", "https://example.org/a", "AI", [], [], 5,
       "Summary", "Explanation", "Why it matters", None)


class PreviewAndStreamingApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(api.app)

    def test_preview_found(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchone.return_value = ROW
        with patch.object(api, "get_connection", return_value=conn):
            response = self.client.get("/articles/1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["title"], ROW[1])
        conn.cursor.return_value.close.assert_called_once()
        conn.close.assert_called_once()

    def test_actual_publisher_image_and_legacy_description(self):
        url = "https://arstechnica.com/science/story/"
        image = "https://cdn.arstechnica.net/wp-content/uploads/story.jpg"
        row = (*ROW[:3], url, *ROW[4:])
        self.assertEqual(api.serialize_article((*row, image, None))["image_url"], image)
        self.assertEqual(api.serialize_article((*row, None, f'<img src="{image}">'))["image_url"], image)
        self.assertIsNone(api.serialize_article((*row, "https://unrelated.example/photo.jpg", None))["image_url"])

    def test_preview_missing(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchone.return_value = None
        with patch.object(api, "get_connection", return_value=conn):
            self.assertEqual(self.client.get("/articles/999").status_code, 404)

    def test_limit_bounds(self):
        with patch.object(api, "get_connection") as db:
            self.assertEqual(self.client.get("/articles?limit=201").status_code, 422)
            db.assert_not_called()

    def test_chat_question_length(self):
        with patch.object(api, "answer_question") as answer:
            response = self.client.post("/chat", json={"question": "x"*8001})
            self.assertIn("error", response.json())
            answer.assert_not_called()

    def test_context_is_forwarded_without_persistence(self):
        with patch.object(api, "answer_question", return_value=("Answer", [])) as mock:
            response = self.client.post("/chat", json={"question": "Why?", "conversation_context": "Prior turn"})
        self.assertEqual(response.status_code, 200)
        mock.assert_called_once_with("Why?", conversation_context="Prior turn")

    def test_sdk_stream_is_closed_and_only_visible_text_is_emitted(self):
        stream = MagicMock()
        stream.__iter__.return_value = iter([
            SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=None))], usage=None),
            SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="Hello"))], usage=None),
        ])
        client = MagicMock()
        client.chat.completions.create.return_value = stream
        with patch.object(research_engine, "client", client):
            result = list(research_engine.stream_research_answer("Question", [], route_query("What is RAM?"),
                                                                conversation_context="Prior turn"))
        self.assertEqual(result, ["Hello"])
        kwargs = client.chat.completions.create.call_args.kwargs
        self.assertTrue(kwargs["stream"])
        self.assertIn("Prior turn", kwargs["messages"][-1]["content"])
        stream.close.assert_called_once()

    def test_stream_explicitly_disabled(self):
        with patch.dict(os.environ, {"SYNAPTIX_CHAT_STREAM": "0"}):
            self.assertEqual(self.client.post("/chat/stream", json={"question": "Test"}).status_code, 409)

    def test_fast_definition_and_current_news(self):
        with (patch.dict(os.environ, {"SYNAPTIX_EXPERIMENTAL_RESEARCH": "0"}),
              patch.object(research_engine, "_baseline_sources", return_value=[]) as search,
              patch.object(research_engine, "stream_research_answer", side_effect=lambda *a, **k: iter(["GPU"]))):
            def run(question, **kwargs):
                lines = list(research_engine.stream_answer_events(question, allow_web=False, **kwargs))
                self.assertIn('"type": "done"', lines[-1])
            run("Explain NVIDIA CUDA in simple terms.")
            search.assert_not_called()
            run("What is the latest GPU price?")
            search.assert_called_once_with("What is the latest GPU price?", False)
            run("What is RAM?", conversation_context="Previous turn")
            self.assertEqual(search.call_count, 2)

    def test_local_retrieval_overlaps_planning(self):
        from threading import Event
        started = Event()
        planned = Event()
        def local(question):
            started.set()
            self.assertTrue(planned.wait(3))
            return []
        def plan(question):
            self.assertTrue(started.wait(3))
            planned.set()
            return {"needs_web": False}
        with (patch.object(research_engine, "collect_database_sources", local),
              patch.object(research_engine, "plan_research", plan)):
            self.assertEqual(research_engine._baseline_sources("news", True), [])

    def test_stream_default_without_experimental_retrieval(self):
        with (patch.dict(os.environ, {"SYNAPTIX_EXPERIMENTAL_RESEARCH": "0"}),
              patch.object(api, "stream_answer_events", return_value=iter([
                  event("delta", text="Hello"), event("done", answer="Hello", sources=[])
              ])) as mock):
            response = self.client.post("/chat/stream", json={"question": "Test"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("application/x-ndjson", response.headers["content-type"])
        self.assertIn('"type": "done"', response.text)
        mock.assert_called_once_with("Test")


class WireEndpointTests(unittest.TestCase):
    def test_live_wire_is_uncached_and_independent_of_postgres(self):
        headline = {"url":"https://openai.com/news/", "title":"Test", "source":"OpenAI",
                    "published_at":"2026-01-01T10:00:00Z"}
        with (patch("live_wire.headlines", return_value=(headline,)),
              patch.object(api, "get_connection", side_effect=AssertionError("unexpected DB request"))):
            response = TestClient(api.app).get("/wire")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json(), {"headlines":[headline]})


class OriginalSourceApiTests(unittest.TestCase):
    def test_only_uses_indexed_article_url(self):
        client = TestClient(api.app)
        url = "https://openai.com/news/story/"
        with patch.object(api, "get_connection") as connect, patch("original_excerpt.fetch_excerpt") as fetch:
            cursor = connect.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value
            cursor.fetchone.side_effect = [(url,), None]
            fetch.return_value = {"publisher": "OpenAI", "excerpt": "Example paragraph."}
            response = client.get("/articles/4/original")
            self.assertEqual(response.json(), fetch.return_value)
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertEqual(cursor.execute.call_args.args[1], (4,))
            self.assertEqual(client.get("/articles/5/original").status_code, 404)
            fetch.assert_called_once_with(url)


if __name__ == "__main__":
    unittest.main()
