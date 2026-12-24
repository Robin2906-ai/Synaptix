"""Generate a human-review template from fixed synthetic retrieval queries.

Read-only local retrieval. No LLM/web calls and no files written by default.
Opt-in review shows indexed public article snippets in the terminal.
"""
import argparse
import json
import sys
from release_evaluation import select_cases


def review(cases, *, apply=False, retrieve=None, rank=None, display=None):
    if not apply:
        return {"mode": "dry-run", "case_ids": [c[0] for c in cases],
                "paid_calls": 0, "database_access": False}
    if retrieve is None:
        from hybrid_retrieval import retrieve_hybrid
        retrieve = retrieve_hybrid
    if rank is None:
        from local_reranker import rerank_candidates
        rank = rerank_candidates
    if display is None:
        display = lambda message: print(message, file=sys.stderr)
    template = []
    for case_id, group, prompt in cases:
        candidates = rank(prompt, retrieve(prompt, limit=20))
        display(f"\n{case_id} ({group}) — inspect the synthetic prompt in release_evaluation.py")
        rows = []
        for candidate in candidates:
            display(f"Chunk {candidate['chunk_id']}; article {candidate['article_id']}; "
                    f"{candidate.get('title', '')}\n{str(candidate.get('content', ''))[:500]}\n")
            rows.append({"chunk_id": candidate["chunk_id"], "article_id": candidate["article_id"],
                         "score": float(candidate["reranker_score"]), "relevant": None})
        # Both founders label separately. Unreviewed nulls fail calibration.
        template.append({"case_id": case_id, "split": "calibration" if int(case_id[1:]) % 2 else "heldout",
                         "has_evidence": None, "candidates": rows})
    return template


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", action="store_true", help="Explicitly load local models and read the corpus")
    parser.add_argument("--max-questions", type=int, default=3, choices=range(1, 11))
    parser.add_argument("--ids", nargs="+")
    parser.add_argument("--group", default="all")
    args = parser.parse_args()
    cases = select_cases(args.group, args.max_questions, args.ids)
    print(json.dumps(review(cases, apply=args.review), indent=2))


if __name__ == "__main__":
    main()
