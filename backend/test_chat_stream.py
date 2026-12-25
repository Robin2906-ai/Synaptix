import json
import unittest
from unittest.mock import Mock, patch
from chat_stream import stream_events


class StreamingTests(unittest.TestCase):
    def test_stream_sequence(self):
        prepare = Mock(return_value=([], "config", {}))
        generate = Mock(return_value=iter(["Hi ", "there"]))
        cite = Mock(return_value=[])
        items = [json.loads(e) for e in stream_events("query", prepare=prepare, generate=generate, cite=cite)]
        self.assertEqual([e["type"] for e in items], ["status", "status", "delta", "delta", "done"])
        self.assertEqual(items[-1]["answer"], "Hi there")
        cite.assert_called_once_with("Hi there", [])
        generate.assert_called_once()

    def test_error_sanitization_and_no_retry(self):
        prepare = Mock(side_effect=RuntimeError("private query"))
        generate = Mock()
        with patch("builtins.print") as log:
            events = list(stream_events("private query", prepare=prepare, generate=generate, cite=Mock()))
        self.assertEqual(json.loads(events[-1])["type"], "error")
        self.assertNotIn("private query", "".join(events))
        self.assertNotIn("private query", str(log.call_args_list))
        generate.assert_not_called()
        prepare.assert_called_once()

    def test_generator_close_cleans_up_upstream(self):
        closed = []
        def generate(*args):
            try:
                yield "partial"
                yield "more"
            finally:
                closed.append(True)
        events = stream_events("q", prepare=lambda _: ([], None, {}), generate=generate, cite=Mock())
        next(events)
        next(events)
        next(events)
        events.close()
        self.assertEqual(closed, [True])

    def test_empty_response_is_error(self):
        items = list(stream_events("q", prepare=lambda _: ([], None, {}), generate=lambda *a: iter([]), cite=Mock()))
        self.assertEqual(json.loads(items[-1])["type"], "error")


if __name__ == "__main__":
    unittest.main()
