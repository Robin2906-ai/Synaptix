"""Experimental, local second-stage ranking for Synaptix hybrid retrieval.

Importing this module neither loads a model nor connects to the database.
No user questions, passages, or scores are persisted by this module.
"""

import math
import time
from collections import Counter
from functools import lru_cache
from threading import Lock

MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L6-v2"
MAX_CANDIDATES = 30
DEFAULT_CANDIDATES = 20
DEFAULT_LIMIT = 5
DEFAULT_TOKEN_BUDGET = 1000
DEFAULT_MAX_PER_ARTICLE = 2
BATCH_SIZE = 8


_model_lock = Lock()


@lru_cache(maxsize=1)
def _load_cross_encoder():
    from sentence_transformers import CrossEncoder
    return CrossEncoder(MODEL_NAME, max_length=512)


def get_cross_encoder():
    """Single-flight loading; first use may download model weights."""
    with _model_lock:
        return _load_cross_encoder()


def _question_text(question):
    if not isinstance(question, str):
        raise TypeError("Question must be a string.")
    if not question.strip():
        raise ValueError("Question cannot be empty.")
    return question.strip()


def _validate_int(name, value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer between {minimum} and {maximum}.")


def rerank_candidates(question, candidates, *, model=None):
    """Score at most 30 unique chunks; keep RRF order when scores tie.

    The original dictionaries are not modified. Relevance scores are ranking
    signals, not probabilities or evidence-sufficiency guarantees.
    """
    question = _question_text(question)
    rows = []
    seen = set()
    for candidate in candidates:
        chunk_id = candidate.get("chunk_id")
        article_id = candidate.get("article_id")
        count = candidate.get("token_count")
        content = candidate.get("content")
        if (
            type(chunk_id) is not int
            or type(article_id) is not int
            or type(count) is not int
            or count <= 0
            or not isinstance(content, str)
            or not content.strip()
            or chunk_id in seen
        ):
            continue
        seen.add(chunk_id)
        rows.append(dict(candidate))
        if len(rows) == MAX_CANDIDATES:
            break

    if not rows:
        return []

    pairs = [
        (question, f"{row.get('title') or ''}\n{row['content']}")
        for row in rows
    ]
    if model is None:
        model = get_cross_encoder()

    scores = model.predict(pairs, batch_size=BATCH_SIZE, show_progress_bar=False)
    if len(scores) != len(rows):
        raise ValueError("Unexpected reranker score count.")

    for row, score in zip(rows, scores):
        score = float(score)
        if not math.isfinite(score):
            raise ValueError("Non-finite reranker score.")
        row["reranker_score"] = score

    # Python's stable sort preserves the original RRF ranking on ties.
    rows.sort(key=lambda row: -row["reranker_score"])
    for rank, row in enumerate(rows, start=1):
        row["reranker_rank"] = rank
    return rows


def select_context(ranked, *, limit=DEFAULT_LIMIT,
                   token_budget=DEFAULT_TOKEN_BUDGET,
                   max_per_article=DEFAULT_MAX_PER_ARTICLE):
    """Bound the selected evidence using stored MiniLM token counts."""
    _validate_int("limit", limit, 0, MAX_CANDIDATES)
    _validate_int("token_budget", token_budget, 0, 100000)
    _validate_int("max_per_article", max_per_article, 1, MAX_CANDIDATES)
    if not limit or not token_budget:
        return []
    chosen = []
    seen_content = set()
    article_counts = Counter()
    used = 0

    for row in ranked:
        if len(chosen) >= limit:
            break
        normalized = " ".join(row["content"].casefold().split())
        article_id = row["article_id"]
        count = row["token_count"]
        if (
            normalized in seen_content
            or article_counts[article_id] >= max_per_article
            or used + count > token_budget
        ):
            continue
        chosen.append(row)
        seen_content.add(normalized)
        article_counts[article_id] += 1
        used += count
    return chosen


def retrieve_reranked(question, *, limit=DEFAULT_LIMIT,
                      candidate_limit=DEFAULT_CANDIDATES,
                      token_budget=DEFAULT_TOKEN_BUDGET,
                      max_per_article=DEFAULT_MAX_PER_ARTICLE,
                      model=None, retriever=None):
    """Retrieve read-only hybrid candidates, then locally rerank and select."""
    question = _question_text(question)
    _validate_int("limit", limit, 0, MAX_CANDIDATES)
    _validate_int("candidate_limit", candidate_limit, 1, MAX_CANDIDATES)
    _validate_int("token_budget", token_budget, 0, 100000)
    _validate_int("max_per_article", max_per_article, 1, MAX_CANDIDATES)
    if limit > candidate_limit:
        raise ValueError("limit cannot exceed candidate_limit.")
    if not limit or not token_budget:
        return []

    if retriever is None:
        from hybrid_retrieval import retrieve_hybrid

        retriever = retrieve_hybrid
    candidates = retriever(question, limit=candidate_limit)
    # Restrict scoring even if an injected retriever exceeds its contract.
    ranked = rerank_candidates(question, candidates[:candidate_limit], model=model)
    return select_context(
        ranked, limit=limit, token_budget=token_budget,
        max_per_article=max_per_article,
    )


def main():
    """Small, read-only smoke benchmark using synthetic questions, not user data."""
    from hybrid_retrieval import retrieve_hybrid
    from chunk_retrieval import get_query_embedding

    tests = {
        "Q01": "Explain NVIDIA CUDA.",
        "Q02": "What is CXL technology?",
        "Q03": "Explain Samsung PIM.",
        "Q04": "How to make chocolate cake?",
        "Q05": "What is memory-safe programming?",
    }

    print("SYNAPTIX: LOCAL RERANKING SMOKE BENCHMARK")
    print("Warming up models (first run may download model weights)...")
    get_query_embedding("Embedding warmup")
    model = get_cross_encoder()
    model.predict([("Warmup", "Warmup passage")], show_progress_bar=False)

    for label, question in tests.items():
        started = time.perf_counter()
        candidates = retrieve_hybrid(question, limit=DEFAULT_CANDIDATES)
        retrieved = time.perf_counter()
        ranked = rerank_candidates(question, candidates, model=model)
        selected = select_context(ranked)
        finished = time.perf_counter()

        baseline = select_context(candidates)
        print(f"\nTEST: {label}")
        print(f"Candidates: {len(candidates)}")
        print(f"Hybrid retrieval: {(retrieved - started) * 1000:.2f} ms")
        print(f"Reranking + selection: {(finished - retrieved) * 1000:.2f} ms")
        print("RRF selected IDs:", [row["chunk_id"] for row in baseline])
        print("Reranked selected IDs:", [row["chunk_id"] for row in selected])
        print("RRF context tokens:", sum(row["token_count"] for row in baseline))
        print("Reranked context tokens:", sum(row["token_count"] for row in selected))
        for row in selected:
            print(f"  Chunk {row['chunk_id']}: score={row['reranker_score']:.4f}")
        print("Status:", "REVIEW REQUIRED" if selected else "NO CANDIDATES SELECTED")

    print("\nPaid LLM calls: 0")
    print("Database modifications: 0")
    print("Benchmark files written: 0")
    print("Relevance and latency must be evaluated before production integration.")


if __name__ == "__main__":
    main()
