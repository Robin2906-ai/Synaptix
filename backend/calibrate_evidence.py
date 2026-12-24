"""Offline threshold evaluation using independently reviewed synthetic cases.

Input is an ignored, local JSON file containing case IDs, held-out split labels,
and reviewed scores. Never include conversation, article content or real user text.
No model/provider calls, database access, output files, or automatic promotion.
"""
import argparse
import json
import math
from pathlib import Path


def validate_labels(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected reviewed cases.")
    ids = set()
    for row in rows:
        if (not isinstance(row, dict) or type(row.get("case_id")) is not str
                or row["case_id"] in ids or row.get("split") not in {"calibration", "heldout"}
                or type(row.get("has_evidence")) is not bool or not isinstance(row.get("candidates"), list)):
            raise ValueError("Invalid reviewed case.")
        ids.add(row["case_id"])
        for candidate in row["candidates"]:
            if (not isinstance(candidate, dict) or type(candidate.get("score")) not in (int, float)
                    or not math.isfinite(candidate["score"]) or type(candidate.get("relevant")) is not bool):
                raise ValueError("Invalid candidate judgment.")
        if not row["has_evidence"] and any(c["relevant"] for c in row["candidates"]):
            raise ValueError("Inconsistent evidence judgment.")
    return rows


def metrics(rows, *, min_chunk, min_top):
    tp = fp = fn = tn = relevant = selected = supported = 0
    for row in rows:
        candidates = row["candidates"]
        eligible = [c for c in candidates if c["score"] >= min_chunk]
        accepted = bool(eligible and max(c["score"] for c in candidates) >= min_top)
        chosen = eligible if accepted else []
        # An accept with only irrelevant chunks is a false acceptance even if
        # the wider corpus contains evidence. Record missed relevant cases too.
        correct = any(c["relevant"] for c in chosen)
        tp += bool(accepted and correct and row["has_evidence"])
        fp += bool(accepted and not correct)
        fn += bool(row["has_evidence"] and not correct)
        tn += bool(not row["has_evidence"] and not accepted)
        selected += len(chosen)
        supported += sum(c["relevant"] for c in chosen)
        relevant += sum(c["relevant"] for c in candidates)
    return {
        "cases": len(rows), "true_accepts": tp, "false_accepts": fp,
        "missed_evidence_cases": fn, "true_rejections": tn,
        "candidate_precision": supported / selected if selected else None,
        "candidate_recall": supported / relevant if relevant else None,
    }


def recommend(rows):
    validate_labels(rows)
    calibration = [r for r in rows if r["split"] == "calibration"]
    heldout = [r for r in rows if r["split"] == "heldout"]
    for split in (calibration, heldout):
        if len(split) < 4 or {r["has_evidence"] for r in split} != {False, True}:
            raise ValueError("Each split needs at least four reviewed cases including evidence-present and evidence-absent queries.")
    # Conservative objective: minimize false accepts, then missed evidence.
    options = []
    for chunk in (-2.0, 0.0, 1.0, 2.0, 3.0, 4.0, 5.0):
        for top in (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0):
            if top < chunk:
                continue
            score = metrics(calibration, min_chunk=chunk, min_top=top)
            options.append((score["false_accepts"], score["missed_evidence_cases"], -score["true_accepts"], -top, -chunk, chunk, top))
    _, _, _, _, _, chunk, top = min(options)
    return {"recommended_for_review_only": {"min_chunk_score": chunk, "min_top_score": top},
            "calibration": metrics(calibration, min_chunk=chunk, min_top=top),
            "heldout": metrics(heldout, min_chunk=chunk, min_top=top),
            "baseline_heldout": metrics(heldout, min_chunk=2, min_top=3),
            "limitations": "Candidate-level score screening only; not full selection, factual verification, or production promotion."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels", type=Path)
    args = parser.parse_args()
    print(json.dumps(recommend(json.loads(args.labels.read_text(encoding="utf-8"))), indent=2))


if __name__ == "__main__":
    main()
