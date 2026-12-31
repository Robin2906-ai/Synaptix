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

## Tokens per question (30 December 2026)

The same 283 articles, counted with the public `gpt-4o` tokenizer, so the provider's own count can differ slightly. No paid calls were made.

| Sent to the AI for one question (median) | Before | After |
| --- | ---: | ---: |
| No story open, stored stories only | 3,582 | 974 |
| Story open | 6,366 | 1,010 |
| Instructions, included above | 742 | 411 |
| Added when the web is searched | about 7,400 (10 pages) to 21,800 (30 pages) | at most about 900 |
| Extra AI call to plan the search | 1 | 0 |

"Before" is the median of 18 of the 54 questions and "after" of all 54. The web rows are estimates from stored articles cut to the page limits, because no live search was made.

| Does the exact fact reach the AI? | Before | After |
| --- | ---: | ---: |
| 54 earlier questions, no story open | 54 | 54 |
| 54 earlier questions, story open | 54 | 54 |
| 21 new questions, no story open | 19 | 19 |
| 21 new questions, story open | 21 | 21 |
| 16 final questions, no story open | 12 | 14 |
| 16 final questions, story open | 16 | 15 |

- The 21 questions were worded differently from the articles. Their first run found 18 and 20, which led to sending more passages when none clearly answers. The 16 final questions were asked once, after the rules were fixed.
- Choosing the passages took a median of about 0.2 to 0.4 seconds.
- A fact counts only when it comes from the expected article, so another article with the same answer counts as a miss.
- This measures what is sent, not the written answers. The thinking level was lowered from medium to low for most questions, and its effect on tokens and quality needs live answers to measure.

## Tokens after the second round (31 December 2026)

Same articles, same 91 questions, same counting. No paid calls were made.

| Sent to the AI for one question | 30 December | 31 December |
| --- | ---: | ---: |
| No story open, median | 974 | 692 |
| Story open, median | 1,010 | 809 |
| Exact fact reaches the AI, no story open | 87 of 91 | 87 of 91 |
| Exact fact reaches the AI, story open | 90 of 91 | 90 of 91 |
| "Explain simply", "Why does it matter?", latest-news questions | about 1,000 | 0 |

| Sent to the AI for one collected story (mean of 283) | Before | After |
| --- | ---: | ---: |
| Instructions | 549 | 346 |
| Article text | 1,771 | 803 |

- The limit for leaving out weaker passages was chosen on these same 91 questions, so new questions may do slightly worse.
- Sending only the best sentences of each passage would have saved about 100 more tokens, but lost 5 to 7 facts, so it was not kept.
- Whether shorter article text changes the quality of briefings needs live calls to judge.
