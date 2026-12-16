
import os
import time
import statistics

import psycopg

from psycopg import sql
from psycopg.rows import dict_row

from openai_config import load_project_env

from chunk_retrieval import (
    get_query_embedding,
    select_chunks
)


INDEXES = {
    "V1": "article_chunks",
    "V2": "article_chunks_v2"
}

LIMIT = 5
CANDIDATE_LIMIT = 30
MIN_SIMILARITY = 0.45
TOKEN_BUDGET = 2000
REPEATS = 3


TEST_QUESTIONS = [
    {
        "id": "Q01",
        "question": (
            "Explain Samsung's processing-in-memory technology."
        )
    },
    {
        "id": "Q02",
        "question": (
            "How does near-memory computing improve performance?"
        )
    },
    {
        "id": "Q03",
        "question": (
            "What is NVIDIA's CUDA architecture?"
        )
    },
    {
        "id": "Q04",
        "question": (
            "How do large language models use memory?"
        )
    },
    {
        "id": "Q05",
        "question": (
            "Explain memory-safe systems programming."
        )
    },
    {
        "id": "Q06",
        "question": (
            "What is CXL technology?"
        )
    },
    {
        "id": "Q07",
        "question": (
            "How can semiconductor chips become more efficient?"
        )
    },
    {
        "id": "Q08",
        "question": (
            "How does artificial intelligence accelerate computing?"
        )
    },
    {
        "id": "Q09",
        "question": (
            "How do I bake a chocolate cake?"
        )
    },
    {
        "id": "Q10",
        "question": (
            "What are the rules of professional tennis?"
        )
    }
]


def fetch_candidates(
    connection,
    table_name,
    query_vector
):

    if table_name not in INDEXES.values():
        raise ValueError("Invalid index.")

    statement = sql.SQL("""
        SELECT
            c.chunk_id,
            c.article_id,
            c.chunk_index,
            c.content,
            c.token_count,
            a.title,
            a.source,
            a.url,
            a.category,
            c.embedding <=> %s::vector AS distance
        FROM {} c
        JOIN articles a
            ON a.id = c.article_id
        WHERE a.is_tech = TRUE
        ORDER BY distance ASC
        LIMIT %s
    """).format(
        sql.Identifier(table_name)
    )

    with connection.cursor() as cursor:

        cursor.execute(
            statement,
            (
                query_vector,
                CANDIDATE_LIMIT
            )
        )

        return cursor.fetchall()


def benchmark_index(
    connection,
    table_name,
    query_vector
):

    timings = []

    selected = []
    candidates = []

    for _ in range(REPEATS):

        started = time.perf_counter()

        candidates = fetch_candidates(
            connection,
            table_name,
            query_vector
        )

        selected = select_chunks(
            candidates,
            limit=LIMIT,
            min_similarity=MIN_SIMILARITY,
            token_budget=TOKEN_BUDGET
        )

        elapsed = (
            time.perf_counter() - started
        ) * 1000

        timings.append(elapsed)

    total_tokens = sum(
        item["token_count"]
        for item in selected
    )

    similarities = [
        item["similarity"]
        for item in selected
    ]

    best_candidate = max(
        (
            1.0 - float(item["distance"])
            for item in candidates
            if item["distance"] is not None
        ),
        default=None
    )

    return {
        "chunks": len(selected),
        "articles": len({
            item["article_id"]
            for item in selected
        }),
        "tokens": total_tokens,
        "best_candidate": best_candidate,
        "avg_similarity": (
            statistics.mean(similarities)
            if similarities else None
        ),
        "latency_ms": statistics.median(
            timings
        ),
        "rejected": not bool(selected),
        "titles": list(dict.fromkeys(
            item["title"]
            for item in selected
        )),
        "article_ids": {
            item["article_id"]
            for item in selected
        }
    }


def format_score(value):

    if value is None:
        return "N/A"

    return f"{value:.4f}"


def print_result(version, result):

    print(f"\n{version} RESULTS")

    print(f"Chunks: {result['chunks']}")
    print(f"Articles: {result['articles']}")
    print(f"Context tokens: {result['tokens']}")

    print(
        "Best candidate similarity: "
        + format_score(
            result["best_candidate"]
        )
    )

    print(
        "Average selected similarity: "
        + format_score(
            result["avg_similarity"]
        )
    )

    print(
        f"Median retrieval latency: "
        f"{result['latency_ms']:.2f} ms"
    )

    print(
        "Status: "
        + (
            "INSUFFICIENT EVIDENCE"
            if result["rejected"]
            else "CHUNKS FOUND"
        )
    )

    for title in result["titles"]:
        print(f"  - {title}")


def summarize(results):

    print("\n" + "=" * 50)
    print("FINAL BENCHMARK SUMMARY")
    print("=" * 50)

    totals = {}

    for version in INDEXES:

        rows = results[version]

        total_tokens = sum(
            row["tokens"]
            for row in rows
        )

        totals[version] = total_tokens

        print(f"\n{version}")

        print(
            f"Questions tested: {len(rows)}"
        )

        print(
            f"Total retrieved chunks: "
            f"{sum(r['chunks'] for r in rows)}"
        )

        print(
            f"Total context tokens: "
            f"{total_tokens}"
        )

        print(
            f"Average tokens per question: "
            f"{total_tokens / len(rows):.2f}"
        )

        print(
            f"Median retrieval latency: "
            f"{statistics.median(r['latency_ms'] for r in rows):.2f} ms"
        )

        print(
            f"Rejected questions: "
            f"{sum(r['rejected'] for r in rows)}"
        )

    print("\n========== TOKEN COMPARISON ==========")

    old = totals["V1"]
    new = totals["V2"]

    print(f"V1 context tokens: {old}")
    print(f"V2 context tokens: {new}")

    print(f"Tokens saved: {old - new}")

    if old:

        reduction = (
            (old - new) / old
        ) * 100

        print(
            f"Context token reduction: "
            f"{reduction:.2f}%"
        )

    matched_pairs = [
        (v1, v2)
        for v1, v2 in zip(
            results["V1"],
            results["V2"]
        )
        if not v1["rejected"]
        and not v2["rejected"]
    ]

    print(
        f"Questions accepted by both: "
        f"{len(matched_pairs)}"
    )

    if matched_pairs:

        old_matched = sum(
            a["tokens"]
            for a, b in matched_pairs
        )

        new_matched = sum(
            b["tokens"]
            for a, b in matched_pairs
        )

        print(
            f"Matched V1 tokens: "
            f"{old_matched}"
        )

        print(
            f"Matched V2 tokens: "
            f"{new_matched}"
        )

        if old_matched:

            print(
                f"Matched-query reduction: "
                f"{(old_matched - new_matched) / old_matched * 100:.2f}%"
            )

    print("\nPaid API calls: 0")
    print("Database modifications: 0")
    print("Benchmark files written: 0")
    print("Manual relevance review required.")


def run_benchmark():

    load_project_env()

    database_url = os.getenv(
        "DATABASE_URL",
        "dbname=technews"
    )

    results = {
        version: []
        for version in INDEXES
    }

    print("Warming up embedding model...")

    warmup_vector = get_query_embedding(
        "Computer technology"
    )

    with psycopg.connect(
        database_url,
        row_factory=dict_row
    ) as connection:

        connection.read_only = True

        # Warm up both database retrieval paths.
        for table_name in INDEXES.values():

            fetch_candidates(
                connection,
                table_name,
                warmup_vector
            )

        for index, test in enumerate(
            TEST_QUESTIONS
        ):

            print("\n" + "=" * 50)

            # Log test ID, not question content.
            print(f"TEST: {test['id']}")

            query_vector = get_query_embedding(
                test["question"]
            )

            # Alternate execution order to reduce
            # systematic cache-order bias.
            order = (
                ["V1", "V2"]
                if index % 2 == 0
                else ["V2", "V1"]
            )

            comparison = {}

            for version in order:

                result = benchmark_index(
                    connection,
                    INDEXES[version],
                    query_vector
                )

                results[version].append(result)

                comparison[version] = result

                print_result(
                    version,
                    result
                )

            shared = (
                comparison["V1"]["article_ids"]
                & comparison["V2"]["article_ids"]
            )

            print(
                f"\nShared retrieved articles: "
                f"{len(shared)}"
            )

    summarize(results)


if __name__ == "__main__":

    try:
        run_benchmark()

    except Exception as error:

        print(
            f"Benchmark failed: "
            f"{type(error).__name__}"
        )

        raise SystemExit(1)
