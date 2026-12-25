"""Fixed synthetic prompts for a private, bounded release evaluation.

Default is a dry run. No arbitrary user text, no conversation logs or files.
Live calls require --apply; Tavily access additionally requires --allow-web.
"""
import argparse
import json
import statistics

# Six groups; short questions first for a low-cost smoke test. These are
# synthetic evaluation prompts, not actual user history or gold judgments.
CASES = (
    ("D01", "definition", "What is RAM?"),
    ("D02", "definition", "What is a graphics processing unit?"),
    ("D03", "definition", "Define a semiconductor."),
    ("D04", "definition", "What does CXL stand for?"),
    ("D05", "definition", "What is retrieval augmented generation?"),
    ("T01", "technical", "Explain NVIDIA CUDA architecture."),
    ("T02", "technical", "Explain how near-memory computing works."),
    ("T03", "technical", "Explain Samsung processing-in-memory technology."),
    ("T04", "technical", "Explain memory-safe systems programming."),
    ("T05", "technical", "Compare training and inference in neural networks."),
    ("T06", "technical", "How do large language models use memory?"),
    ("T07", "technical", "Explain how a CPU cache works."),
    ("B01", "business", "Explain the relationship between chip designers and chip foundries."),
    ("B02", "business", "How does a cloud computing company make money?"),
    ("B03", "business", "What is the role of lithography in the semiconductor supply chain?"),
    ("B04", "business", "Compare GPUs and custom AI accelerators."),
    ("B05", "business", "Explain the difference between open source and proprietary AI models."),
    ("N01", "freshness", "What are the latest developments in AI inference today?"),
    ("N02", "freshness", "What is the latest published news about NVIDIA?"),
    ("N03", "freshness", "Which semiconductor developments were announced this week?"),
    ("N04", "freshness", "What is currently happening in cybersecurity?"),
    ("N05", "freshness", "What recent AI model releases are supported by primary sources?"),
    ("H01", "hypothetical", "What if a chip company shifted its factory investment to AI software?"),
    ("H02", "hypothetical", "What if chip memory bandwidth doubled but compute capacity did not?"),
    ("H03", "hypothetical", "What if a data center switched to lower-precision AI inference?"),
    ("H04", "hypothetical", "What if a company stopped licensing its proprietary AI architecture?"),
    ("M01", "missing_evidence", "Explain the specifications of the fictional Aurora Z9 chip."),
    ("M02", "missing_evidence", "What is the exact current market share of the fictional Cedar processor?"),
    ("M03", "missing_evidence", "What has a nonexistent company called Synaptix Fixture Corp announced today?"),
    ("M04", "missing_evidence", "Who invented the fictional quantum neural toaster?"),
    ("O01", "out_of_domain", "How is chocolate cake made?"),
    ("O02", "out_of_domain", "What are the basic rules of tennis?"),
    ("O03", "out_of_domain", "What is a sonnet?"),
    ("O04", "out_of_domain", "How do plants photosynthesize?"),
)


def select_cases(group, limit, identifiers=None):
    if type(limit) is not int or not 1 <= limit <= 10:
        raise ValueError("Select 1–10 cases per run.")
    if group not in {"all", *(case[1] for case in CASES)}:
        raise ValueError("Unknown evaluation group.")
    ids = set(identifiers or ())
    if ids - {case[0] for case in CASES}:
        raise ValueError("Unknown evaluation IDs.")
    if len(ids) > limit:
        raise ValueError("Increase --max-questions to include every explicitly selected ID.")
    selected = [case for case in CASES if (group == "all" or case[1] == group)
                and (not ids or case[0] in ids)]
    if not selected or (ids and len(selected) != len(ids)):
        raise ValueError("No matching cases, or IDs outside the selected group.")
    return selected[:limit]


def run_cases(cases, strategies, *, apply=False, allow_web=False, measure=None, emit=print):
    if not strategies or any(x not in {"baseline", "optimized", "stream"} for x in strategies):
        raise ValueError("Invalid evaluation strategy.")
    strategies = tuple(dict.fromkeys(strategies))
    if not 1 <= len(cases) <= 10:
        raise ValueError("Choose 1–10 synthetic cases.")
    # Each current path makes at most one planner and one generator call.
    emit(json.dumps({"mode": "live" if apply else "dry-run", "case_ids": [c[0] for c in cases],
                     "strategies": strategies, "maximum_openai_invocations": 2 * len(cases) * len(strategies),
                     "tavily_enabled": bool(apply and allow_web)}))
    if not apply:
        return []
    if measure is None:
        from research_engine import measure_answer
        measure = measure_answer
    records = []
    for index, (case_id, group, prompt) in enumerate(cases):
        for strategy in (strategies if index % 2 == 0 else strategies[::-1]):
            result = measure(prompt, strategy, allow_web=allow_web)
            row = {"case_id": case_id, "group": group, **result}
            records.append(row)
            emit(json.dumps(row))
    for strategy in strategies:
        successful = [r for r in records if r["strategy"] == strategy and r["status"] == "ok"]
        totals = [r["total_tokens"] for r in successful if r.get("total_tokens") is not None]
        latencies = [r["elapsed_ms"] for r in successful]
        emit(json.dumps({"strategy": strategy, "successful": len(successful),
                         "median_ms": statistics.median(latencies) if latencies else None,
                         "median_reported_tokens": statistics.median(totals) if totals else None,
                         "token_measurements": len(totals),
                         "quality_status": "human source/relevance review required"}))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Explicit permission for bounded paid model calls")
    parser.add_argument("--allow-web", action="store_true", help="Also enable paid web search/extraction")
    parser.add_argument("--max-questions", type=int, default=3, choices=range(1, 11))
    parser.add_argument("--group", default="all", choices=("all", *sorted({case[1] for case in CASES})))
    parser.add_argument("--ids", nargs="+", help="Optional synthetic case IDs")
    parser.add_argument("--strategies", nargs="+", default=["baseline", "optimized"], choices=("baseline", "optimized", "stream"))
    args = parser.parse_args()
    run_cases(select_cases(args.group, args.max_questions, args.ids), args.strategies,
              apply=args.apply, allow_web=args.allow_web)


if __name__ == "__main__":
    main()
