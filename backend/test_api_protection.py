import os
import unittest
from unittest.mock import patch, MagicMock

from fastapi.testclient import TestClient
import api
from chat_guard import ChatGate, ChatPolicy, invitation_digest

TOKEN = "mock-beta-key-" + "0" * 24


class ProtectionTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(api.app)
        self.gate = ChatGate(ChatPolicy(token=TOKEN, per_minute=1, concurrent=1))
        self.headers = {"Authorization": f"Bearer {TOKEN}"}

    def test_unauthorized_does_not_generate(self):
        with patch.object(api, "get_chat_gate", return_value=self.gate), patch.object(api, "answer_question") as answer:
            response = self.client.post("/chat", json={"question": "test"})
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.headers["cache-control"], "no-store")
            answer.assert_not_called()

    def test_rate_limit(self):
        with patch.object(api, "get_chat_gate", return_value=self.gate), patch.object(api, "answer_question", return_value=("OK", [])) as answer:
            self.assertEqual(self.client.post("/chat", headers=self.headers, json={"question": "test"}).status_code, 200)
            result = self.client.post("/chat", headers=self.headers, json={"question": "test"})
            self.assertEqual(result.status_code, 429)
            self.assertIn("retry-after", result.headers)
            answer.assert_called_once()

    def test_invite_access_and_quota_through_api(self):
        second = "mock-second-invitation-" + "0" * 24
        gate = ChatGate(ChatPolicy(invitation_hashes=(invitation_digest(TOKEN), invitation_digest(second)),
                                   invite_per_minute=1, per_minute=10))
        with patch.object(api, "get_chat_gate", return_value=gate), patch.object(api, "answer_question", return_value=("OK", [])) as answer:
            self.assertEqual(self.client.post("/chat", json={"question": "test"}).status_code, 401)
            self.assertEqual(self.client.post("/chat", headers=self.headers, json={"question": "test"}).status_code, 200)
            self.assertEqual(self.client.post("/chat", headers=self.headers, json={"question": "test"}).status_code, 429)
            self.assertEqual(self.client.post("/chat", headers={"Authorization": "Bearer " + second}, json={"question": "test"}).status_code, 200)
            self.assertEqual(answer.call_count, 2)

    def test_large_body_rejected(self):
        with patch.object(api, "answer_question") as answer:
            response = self.client.post("/chat", content=b"x" * 65537)
            self.assertEqual(response.status_code, 413)
            answer.assert_not_called()

    def test_invalid_input_not_echoed(self):
        response = self.client.post("/chat", json={"question": {"secret": "never-echo-this"}})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn("never-echo-this", response.text)

    def test_stream_releases_lease(self):
        self.gate = ChatGate(ChatPolicy(token=TOKEN, per_minute=10, concurrent=1))
        with patch.dict(os.environ, {"SYNAPTIX_EXPERIMENTAL_RESEARCH": "1"}), patch.object(api, "get_chat_gate", return_value=self.gate), patch.object(api, "stream_answer_events", side_effect=lambda *a, **k: iter(['{"type":"done","answer":"ok","sources":[]}\n'])):
            for _ in range(2):
                response = self.client.post("/chat/stream", headers=self.headers, json={"question": "test"})
                self.assertEqual(response.status_code, 200)

    def test_readiness_does_not_return_database_details(self):
        with patch.object(api, "get_connection", return_value=MagicMock()), patch.object(api, "get_chat_gate", return_value=self.gate), patch("db_setup.schema_status", return_value={"ready": False, "missing_columns": ["private"]}):
            response = self.client.get("/health/ready")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {"status": "not_ready"})
