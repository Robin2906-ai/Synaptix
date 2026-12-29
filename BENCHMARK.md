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

## Full-article passages (29 December 2026)

283 live articles (439,695 words) became about 3,950 passages. 54 questions were written about details from the middle or end of 54 articles. The first 36 were used while building; the last 18 were asked once, after the rules were final.

| Does the exact fact reach the AI? | Briefing search | Passage search | Story open |
| --- | --- | --- | --- |
| 36 development questions | 0 | 36 | 36 |
| 18 unseen questions | 0 | 18 | 18 |

- The first 70 words of each article stood in for its AI briefing, so 0 slightly understates a real briefing.
- 4 of 16 off-topic questions still returned one loosely related source; the rest returned none.
- Finding sources took a median of about 85 ms. Passage search alone took 430 ms over 98,725 passages (about a year of news), comparing every passage.
- This measures whether the evidence is found, not whether the written answer is correct. No live AI answers were scored.
