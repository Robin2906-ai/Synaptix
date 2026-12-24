"""Local read-only benchmark, no OpenAI/Tavily calls and no output files.

Judgments are optional; unknown labels are never reported as accuracy.
Use article IDs across indices because V1/V2 chunk IDs are not comparable.
"""
import argparse
import json
import math
import statistics
import time
from pathlib import Path
from evidence_validator import validate_evidence
from local_reranker import get_cross_encoder, rerank_candidates, select_context

TESTS = {
    "Q01": "Explain NVIDIA CUDA.",
    "Q02": "What is CXL technology?",
    "Q03": "Explain Samsung PIM.",
    "Q04": "How to make chocolate cake?",
    "Q05": "What is memory-safe programming?",
    "Q06": "Explain near-memory computing.",
    "Q07": "How do large language models use memory?",
    "Q08": "How can semiconductor chips become more efficient?",
    "Q09": "What are the rules of professional tennis?",
    "Q10": "Explain AI computing infrastructure.",
}


def ranking_metrics(rows, relevant):
    ids = list(dict.fromkeys(row["article_id"] for row in rows))[:5]
    relevant = set(relevant)
    hits = [int(i in relevant) for i in ids]
    if not relevant:
        return {"rejected": not ids}  # explicitly judged no evidence
    dcg = sum(hit / math.log2(rank + 2) for rank, hit in enumerate(hits))
    ideal = sum(1 / math.log2(rank + 2) for rank in range(min(len(relevant), 5)))
    return {
        "precision_at_5": sum(hits) / 5,
        "recall_at_5": sum(hits) / len(relevant),
        "mrr": next((1 / (i + 1) for i, hit in enumerate(hits) if hit), 0.0),
        "ndcg_at_5": dcg / ideal,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=3, choices=range(1, 11))
    parser.add_argument("--labels", type=Path,
                        help="Optional local JSON object: test ID -> relevant article IDs. Omit unknown tests.")
    args = parser.parse_args()
    labels = json.loads(args.labels.read_text()) if args.labels else {}
    if not isinstance(labels, dict) or any(
        key not in TESTS or not isinstance(value, list)
        or any(type(i) is not int or i <= 0 for i in value)
        for key, value in labels.items()
    ):
        raise ValueError("Invalid judgment file.")

    import os
    import psycopg
    from psycopg.rows import dict_row
    from benchmark_chunk_retrieval import fetch_candidates
    from chunk_retrieval import get_query_embedding, select_chunks
    from hybrid_retrieval import retrieve_hybrid
    from openai_config import load_project_env

    load_project_env()
    get_query_embedding("Embedding warmup")
    model = get_cross_encoder()
    model.predict([("Warmup", "Warmup passage")], show_progress_bar=False)
    names = ("V1", "V2", "HYBRID", "RERANKED", "GATED")
    summary = {name: {"times": [], "tokens": [], "rejected": 0, "metrics": []} for name in names}
    with psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"),
                         row_factory=dict_row) as conn:
        conn.read_only = True
        for test_id, question in TESTS.items():
            durations = {name: [] for name in names}
            for repeat in range(args.repeats):
                rows = {}
                start = time.perf_counter()
                vector = get_query_embedding(question)
                embedding_ms = (time.perf_counter() - start) * 1000
                order = (("V1", "article_chunks"), ("V2", "article_chunks_v2"))
                if repeat % 2:
                    order = order[::-1]
                for name, table in order:
                    start = time.perf_counter()
                    candidates = fetch_candidates(conn, table, vector)
                    rows[name] = select_chunks(candidates, limit=5, token_budget=1000)
                    durations[name].append(embedding_ms + (time.perf_counter() - start) * 1000)

                start = time.perf_counter()
                candidates = retrieve_hybrid(question, limit=20)
                rows["HYBRID"] = select_context(candidates)
                hybrid_ms = (time.perf_counter() - start) * 1000
                durations["HYBRID"].append(hybrid_ms)

                start = time.perf_counter()
                ranked = rerank_candidates(question, candidates, model=model)
                rerank_ms = (time.perf_counter() - start) * 1000
                start = time.perf_counter()
                rows["RERANKED"] = select_context(ranked)
                durations["RERANKED"].append(hybrid_ms + rerank_ms + (time.perf_counter() - start) * 1000)

                start = time.perf_counter()
                decision = validate_evidence(ranked)
                rows["GATED"] = decision.chunks
                durations["GATED"].append(hybrid_ms + rerank_ms + (time.perf_counter() - start) * 1000)

            print(f"\nTEST {test_id}")
            for name in names:
                selected = rows[name]
                tokens = sum(row["token_count"] for row in selected)
                elapsed = statistics.median(durations[name])
                bucket = summary[name]
                bucket["times"].append(elapsed)
                bucket["tokens"].append(tokens)
                bucket["rejected"] += not selected
                print(f"{name}: article_ids={list(dict.fromkeys(r['article_id'] for r in selected))} "
                      f"chunks={len(selected)} tokens={tokens} median_ms={elapsed:.2f}")
                if test_id in labels:
                    scores = ranking_metrics(selected, labels[test_id])
                    bucket["metrics"].append(scores)
                    print("  labeled metrics:", scores)

    print("\nSUMMARY (stored MiniLM context tokens; not OpenAI billable tokens)")
    for name, bucket in summary.items():
        print(f"{name}: tokens={sum(bucket['tokens'])} rejected={bucket['rejected']} "
              f"median_ms={statistics.median(bucket['times']):.2f}")
        for key in ("precision_at_5", "recall_at_5", "mrr", "ndcg_at_5", "rejected"):
            values = [item[key] for item in bucket["metrics"] if key in item]
            if values:
                print(f"  mean {key}={statistics.mean(values):.4f} (n={len(values)})")
    print(f"Judged questions: {len(labels)}/{len(TESTS)}; omitted IDs are unjudged.")
    print("Paid LLM calls: 0; database writes: 0; files written: 0.")
    if not labels:
        print("No relevance judgments supplied; ranking quality is NOT measured.")


if __name__ == "__main__":
    main()
