"""Experimental score gate for local evidence, NOT factual verification.

Raw cross-encoder logits are not calibrated confidence values. Keep the
gate behind an experimental engine switch until labeled evaluation.
"""
from dataclasses import dataclass
import math
from local_reranker import select_context, rerank_candidates


@dataclass(frozen=True)
class EvidenceDecision:
    chunks: tuple
    reason: str
    candidate_count: int
    passing_count: int
    best_score: float | None

    @property
    def needs_research(self):
        return not self.chunks

    @property
    def context_tokens(self):
        return sum(row["token_count"] for row in self.chunks)


# Hypotheses, not tuned thresholds. Requires the MS MARCO logit score scale.
MIN_CHUNK_SCORE = 2.0
MIN_TOP_SCORE = 3.0


def validate_evidence(ranked, *, min_chunk_score=MIN_CHUNK_SCORE,
                      min_top_score=MIN_TOP_SCORE, limit=5,
                      token_budget=1000, max_per_article=2):
    if not (math.isfinite(min_chunk_score) and math.isfinite(min_top_score)
            and min_top_score >= min_chunk_score):
        raise ValueError("Invalid evidence thresholds.")

    valid = []
    for row in ranked:
        try:
            score = float(row["reranker_score"])
            if (not math.isfinite(score) or type(row["chunk_id"]) is not int
                    or type(row["article_id"]) is not int
                    or type(row["token_count"]) is not int or row["token_count"] <= 0
                    or not isinstance(row["content"], str) or not row["content"].strip()):
                continue
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        valid.append(row)

    valid.sort(key=lambda row: -float(row["reranker_score"]))
    if not valid:
        return EvidenceDecision((), "no_valid_candidates", 0, 0, None)
    best = float(valid[0]["reranker_score"])
    passing = [row for row in valid if float(row["reranker_score"]) >= min_chunk_score]
    if best < min_top_score:
        return EvidenceDecision((), "weak_top_candidate", len(valid), len(passing), best)

    chosen = select_context(passing, limit=limit, token_budget=token_budget,
                            max_per_article=max_per_article)
    if not chosen:
        return EvidenceDecision((), "empty_context_budget", len(valid), len(passing), best)
    return EvidenceDecision(tuple(chosen), "local_candidates_for_review",
                            len(valid), len(passing), best)


def retrieve_validated(question, *, candidate_limit=20, limit=5,
                       token_budget=1000, model=None, retriever=None):
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question cannot be empty.")
    if type(candidate_limit) is not int or not 1 <= candidate_limit <= 30:
        raise ValueError("Candidate limit must be between 1 and 30.")
    if type(limit) is not int or not 1 <= limit <= candidate_limit:
        raise ValueError("Invalid selected chunk count.")
    if type(token_budget) is not int or not 1 <= token_budget <= 100000:
        raise ValueError("Invalid token budget.")
    if retriever is None:
        from hybrid_retrieval import retrieve_hybrid
        retriever = retrieve_hybrid
    candidates = retriever(question.strip(), limit=candidate_limit)
    ranked = rerank_candidates(question, candidates[:candidate_limit], model=model)
    return validate_evidence(ranked, limit=limit, token_budget=token_budget)


def article_sources(decision):
    """Combine passages per article for compatibility with existing citations."""
    groups = {}
    for chunk in decision.chunks:
        article_id = chunk["article_id"]
        url = chunk.get("url") or ""
        if not url.startswith(("https://", "http://")):
            continue
        if article_id not in groups:
            distance = chunk.get("similarity")
            groups[article_id] = {
                "article_id": article_id,
                "title": chunk.get("title") or "Article",
                "source": chunk.get("source") or "Database",
                "url": url,
                "category": chunk.get("category") or "Technology",
                "distance": 1.0 - float(distance) if distance is not None else None,
                "type": "database",
                "content": chunk["content"],
                "chunk_ids": [chunk["chunk_id"]],
            }
        else:
            groups[article_id]["content"] += "\n\n" + chunk["content"]
            groups[article_id]["chunk_ids"].append(chunk["chunk_id"])
    return list(groups.values())


if __name__ == "__main__":
    from benchmark_hybrid import main
    main()
