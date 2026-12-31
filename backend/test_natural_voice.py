import io
import os
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import patch

import numpy
from fastapi.testclient import TestClient

import api
import natural_voice
from natural_voice import spoken_text


class SpokenTextTests(unittest.TestCase):
    def test_prices_units_and_names_are_written_out(self):
        for written, said in (
            ("It raised $6.6 billion.", "It raised 6.6 billion dollars."),
            ("at a $157B valuation", "at a 157 billion dollar valuation"),
            ("costs $1,299.99 or €20", "costs 1299 dollars and 99 cents or 20 euros"),
            ("3.5M users, up 20%", "3.5 million users, up 20 percent"),
            ("a 240Hz panel with 16GB", "a 240 hertz panel with 16 gigabytes"),
            ("2026-2027", "2026 to 2027"),
            ("GPT-6 vs. iOS 27.3", "GPT 6 versus eye O S 27.3"),
            ("It works — mostly", "It works, mostly"),
            ("Ready 🤗 now, see https://example.com/a", "Ready now, see"),
            ("Only No. That is all.", "Only No. That is all."),
        ):
            self.assertEqual(spoken_text(written), said)


class SpeechTests(unittest.TestCase):
    def setUp(self):
        self.said = []
        tone = numpy.sin(numpy.arange(2400) / 10).astype(numpy.float32) * 0.2
        self.voice = SimpleNamespace(numpy=numpy, samples=lambda text, speed=1.0: self.said.append(text) or tone)
        natural_voice._recent.clear()
        self.addCleanup(natural_voice._recent.clear)
        self.client = TestClient(api.app)

    def use(self, voice):
        return patch.object(natural_voice, "get_voice", return_value=voice)

    def test_a_part_is_a_wav_that_ends_in_a_pause(self):
        with self.use(self.voice):
            self.assertEqual(self.client.get("/speech").json(), {"available": True})
            sentence = self.client.post("/speech", json={"text": "It costs $5."})
            paragraph = self.client.post("/speech", json={"text": "It costs $5.", "paragraph": True})
            self.client.post("/speech", json={"text": "It costs $5."})
        self.assertEqual(sentence.headers["content-type"], "audio/wav")
        with wave.open(io.BytesIO(sentence.content)) as sound:
            self.assertEqual((sound.getframerate(), sound.getnchannels()), (24000, 1))
            data = numpy.frombuffer(sound.readframes(sound.getnframes()), "<i2")
        self.assertGreater(abs(data[:2400]).max(), 10000)
        self.assertEqual(abs(data[-7000:]).max(), 0)
        self.assertGreater(len(paragraph.content), len(sentence.content))
        # The same part is not made twice.
        self.assertEqual(self.said, ["It costs 5 dollars.", "It costs 5 dollars."])

    def test_without_the_voice_the_browser_is_told(self):
        with self.use(None):
            self.assertEqual(self.client.get("/speech").json(), {"available": False})
            self.assertEqual(self.client.post("/speech", json={"text": "Hello"}).status_code, 404)

    def test_long_or_empty_text_is_refused(self):
        with self.use(self.voice):
            self.assertEqual(self.client.post("/speech", json={"text": "a" * 601}).status_code, 422)
            self.assertEqual(self.client.post("/speech", json={"text": ""}).status_code, 422)
        self.assertEqual(self.said, [])

    def test_a_shared_server_must_turn_it_on(self):
        for mode, choice, expected in (("local", "", True), ("public", "", False), ("beta", "", False), ("public", "1", True), ("local", "0", False)):
            with patch.dict(os.environ, {"SYNAPTIX_DEPLOYMENT_MODE": mode, "SYNAPTIX_NATURAL_VOICE": choice}):
                self.assertEqual(natural_voice.enabled(), expected, (mode, choice))

    def test_a_failed_load_is_tried_once(self):
        with (patch.object(natural_voice, "_voice", None), patch.object(natural_voice, "_failed", False),
              patch.object(natural_voice, "Voice", side_effect=ImportError) as load,
              patch.dict(os.environ, {"SYNAPTIX_NATURAL_VOICE": "1"})):
            self.assertIsNone(natural_voice.get_voice())
            self.assertIsNone(natural_voice.get_voice())
        load.assert_called_once()


if __name__ == "__main__":
    unittest.main()
