from sentence_transformers import SentenceTransformer
from threading import Lock

EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

_embedding_model = None
_model_lock = Lock()


def get_embedding_model():
    """Lazily load and cache the local 384-dimensional embedding model."""
    global _embedding_model
    if _embedding_model is None:
        with _model_lock:
            if _embedding_model is None:
                print("Loading embedding model...")
                _embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
                print("Embedding model loaded!")
    return _embedding_model
