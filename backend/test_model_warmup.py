import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import call, Mock, patch
from threading import Event

from model_warmup import warm_models


class WarmupTests(unittest.TestCase):
    def test_warms_only_requested_models(self):
        embedding = Mock()
        embedding.encode.return_value = [1.0] + [0.0] * 383
        encoder = Mock()
        encoder.predict.return_value = [1.0]
        self.assertEqual(warm_models(embedding_loader=lambda: embedding, reranker=True,
                                    reranker_loader=lambda: encoder)["embedding_dimensions"], 384)
        encoder.predict.assert_called_once()

    def test_rejects_bad_embedding(self):
        embedding = Mock()
        embedding.encode.return_value = [1, 2, 3]
        with self.assertRaises(ValueError):
            warm_models(embedding_loader=lambda: embedding)

    def test_concurrent_embedding_loading_is_single_flight(self):
        import local_embeddings
        model = object()
        started = Event()
        resume = Event()
        def load(_):
            started.set()
            resume.wait(2)
            return model
        with patch.object(local_embeddings, "_embedding_model", None), patch.object(local_embeddings, "SentenceTransformer", side_effect=load) as loader:
            with ThreadPoolExecutor(max_workers=2) as executor:
                first = executor.submit(local_embeddings.get_embedding_model)
                self.assertTrue(started.wait(1))
                second = executor.submit(local_embeddings.get_embedding_model)
                resume.set()
                self.assertIs(first.result(timeout=3), model)
                self.assertIs(second.result(timeout=3), model)
            loader.assert_called_once()

    def test_api_startup_only_warms_when_opted_in(self):
        from fastapi.testclient import TestClient
        from api import app
        with patch.dict(os.environ, {"SYNAPTIX_WARM_LOCAL_MODELS":"0"}), patch("model_warmup.warm_models") as warm:
            with TestClient(app) as client:
                self.assertEqual(client.get("/health/live").status_code, 200)
            warm.assert_not_called()
        with patch.dict(os.environ, {"SYNAPTIX_WARM_LOCAL_MODELS":"1"}), patch("model_warmup.warm_models", return_value={"elapsed_ms":1}) as warm:
            with TestClient(app) as client:
                self.assertEqual(client.get("/health/live").status_code, 200)
            self.assertEqual(warm.call_args_list, [call(), call(reranker=True)])
        # Ask AI still starts without the ranking model.
        with patch.dict(os.environ, {"SYNAPTIX_WARM_LOCAL_MODELS":"1"}), patch("model_warmup.warm_models", side_effect=[{"elapsed_ms":1}, OSError]):
            with TestClient(app) as client:
                self.assertEqual(client.get("/health/live").status_code, 200)


if __name__ == "__main__":
    unittest.main()
