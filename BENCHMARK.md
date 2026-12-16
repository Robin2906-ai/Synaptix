# Retrieval Benchmark

## V1 versus V2

| Metric | V1 | V2 |
|---|---:|---:|
| Indexed articles | 128 | 128 |
| Stored chunks | 184 | 130 |
| Stored tokens | 26913 | 15741 |
| Retrieved tokens | 3250 | 1382 |
| Retrieved chunks | 21 | 12 |
| Median retrieval latency | 1.43 ms | 1.17 ms |
| Rejected questions | 3 | 3 |

## Results

- Stored token reduction: 41.51%
- Retrieved context reduction: 57.48%
- Paid API calls: 0

## Reproduce

From the backend directory, run:

    ../../venv/bin/python benchmark_chunk_retrieval.py

## Limitations

The benchmark covers ten questions.
Token counts use the MiniLM tokenizer.
Actual LLM token savings and answer accuracy
have not yet been validated.
