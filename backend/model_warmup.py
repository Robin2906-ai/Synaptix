"""Optional startup prewarming for local retrieval only, no paid requests."""
import math
import time


def warm_models(*, reranker=False, embedding_loader=None, reranker_loader=None):
    if embedding_loader is None:
        from local_embeddings import get_embedding_model
        embedding_loader = get_embedding_model
    start = time.perf_counter()
    model = embedding_loader()
    vector = list(model.encode("Synthetic local model warmup", normalize_embeddings=True))
    if len(vector) != 384 or not all(math.isfinite(float(x)) for x in vector):
        raise ValueError("Invalid embedding model warmup.")
    if reranker:
        if reranker_loader is None:
            from local_reranker import get_cross_encoder
            reranker_loader = get_cross_encoder
        encoder = reranker_loader()
        scores = encoder.predict([("Synthetic query", "Synthetic passage")], show_progress_bar=False)
        if len(scores) != 1 or not math.isfinite(float(scores[0])):
            raise ValueError("Invalid reranker warmup.")
    return {"embedding_dimensions": len(vector), "reranker": reranker,
            "elapsed_ms": round((time.perf_counter() - start) * 1000, 2)}
