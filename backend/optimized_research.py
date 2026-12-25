"""Experimental, bounded orchestration; injected functions keep tests offline."""
from concurrent.futures import ThreadPoolExecutor

from evidence_validator import retrieve_validated, article_sources
from query_router import Route, route_query


def safe_local_sources(question, config, retrieve=retrieve_validated):
    if not config.database_chunks:
        return []
    try:
        decision = retrieve(question, limit=config.database_chunks,
                            token_budget=min(config.context_token_budget, 2500))
        return article_sources(decision)
    except Exception as error:
        # Never log inputs, passage text, DB error detail or search queries.
        print(f"Experimental retrieval unavailable: {type(error).__name__}")
        return []


def bounded_queries(plan, question, maximum):
    """Deduplicate generated queries, refusing raw-question fallback on planner failure."""
    if not isinstance(plan, dict) or plan.get("planner_failed"):
        return []
    queries = plan.get("queries")
    if not isinstance(queries, list):
        return []
    result = []
    for value in queries:
        if not isinstance(value, str) or not value.strip():
            continue
        value = value.strip()[:500]
        if value not in result:
            result.append(value)
        if len(result) >= maximum:
            break
    return result


def prepare_optimized(question, *, planner, web, merge, local=safe_local_sources):
    """Prepare bounded evidence and route settings without generating an answer."""
    config = route_query(question)
    local_results = []
    web_results = []

    if config.route == Route.QUICK:
        # Timeless short definitions: one generation, no retrieval or planner.
        pass
    elif config.route == Route.KNOWLEDGE:
        local_results = local(question, config)
        if not local_results:
            # Missing/weak local NEWS evidence is not proof of no answer.
            # Planner decides whether a technical explanation needs external evidence.
            plan = planner(question)
            queries = bounded_queries(plan, question, 2)
            if plan.get("needs_web") and queries:
                web_results = web(queries, max_sources=6, results_per_query=5)
    else:
        # Planner in request thread preserves ContextVar benchmark tracking.
        # Local computation can overlap with the network-bound planner.
        with ThreadPoolExecutor(max_workers=2) as executor:
            local_future = executor.submit(local, question, config)
            plan = planner(question)
            count = 4 if config.route == Route.DEEP else 2
            queries = bounded_queries(plan, question, count)
            if plan.get("needs_web") and queries:
                web_future = executor.submit(
                    web, queries, max_sources=config.web_results, results_per_query=5
                )
            else:
                web_future = None
            local_results = local_future.result()
            web_results = web_future.result() if web_future else []

    # Sources in this mode are budgeted; preserve full baseline for opt-out.
    sources = merge(web_results, local_results)
    # Interleave web and local source groups so long scraped pages cannot
    # consume the entire context before a relevant internal chunk is seen.
    if web_results and local_results:
        from itertools import zip_longest
        web_rows = [s for s in sources if s.get("type") == "web"]
        local_rows = [s for s in sources if s.get("type") != "web"]
        sources = [item for pair in zip_longest(web_rows, local_rows) for item in pair if item is not None]
    max_chars = max(0, config.context_token_budget * 4)
    remaining = max_chars
    budgeted = []
    for source in sources:
        if remaining <= 0:
            break
        # Include approximate metadata allowance as well as text.
        metadata = 180 + len(str(source.get("title", ""))) + len(str(source.get("url", "")))
        if remaining <= metadata:
            break
        content = str(source.get("content") or "")[:min(4000, remaining - metadata)]
        if not content.strip():
            continue
        budgeted.append({**source, "number": len(budgeted) + 1, "content": content})
        remaining -= metadata + len(content)

    return budgeted, config, {
        "web_sources": len(web_results), "database_sources": len(local_results),
        "unique_sources": len(budgeted), "route": config.route.value,
    }


def run_optimized(question, *, planner, web, merge, generate, local=safe_local_sources):
    sources, config, counters = prepare_optimized(question, planner=planner, web=web,
                                                   merge=merge, local=local)
    answer = generate(question, sources, max_completion_tokens=config.max_completion_tokens,
                      reasoning_effort=config.reasoning_effort)
    return answer, sources, counters
