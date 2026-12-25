# Phase 3 — Hybrid retrieval and local reranking

**Date:** 24 December 2026  
**Project:** Synaptix — Robin Bavarva and Saumya Shah  
**Status:** Experimental; not connected to production chat.

## Purpose

Semantic search is useful for related meanings, while keyword search helps with exact terms. Synaptix's hybrid retrieval combines the two ranked lists with reciprocal rank fusion (RRF). A second-stage cross-encoder examines the query and each candidate's title and passage together, rather than relying solely on retrieval ranks.

    Query
      -> local 384-dimensional embedding + PostgreSQL full-text search
      -> RRF on article_chunks_v2
      -> top 20 candidates
      -> local MiniLM cross-encoder
      -> ranked chunks, deduplication and context budget
      -> future evidence validation
      -> future production RAG / web fallback

The new module uses the pretrained `cross-encoder/ms-marco-MiniLM-L6-v2` model through the existing sentence-transformers dependency. It lazily loads once per process, scores batches of eight query/passage pairs, and limits inference to at most 30 candidates. The default selection is at most five chunks, two from each article, and 1,000 stored MiniLM tokens. These are experimental settings, not measured optimum values. These token counts are retrieval estimates rather than OpenAI billing tokens; metadata and prompt overhead are not included.

## What changed

- `backend/local_reranker.py`: query/chunk ranking, stable tie handling, validation, deduplication and budget enforcement; optional read-only smoke benchmark.
- `backend/test_local_reranker.py`: offline tests with injected fake model and retrieval function.
- Existing hybrid retrieval, the production research engine, database schema, local embeddings and GPT-6 Luna configuration remain unchanged.

Neither module stores or logs raw user questions, search queries, or conversation content. The demo prints synthetic test identifiers, chunk IDs, scores, timing and counts. No paid LLM calls, database writes, or saved benchmark files are involved. A first run may download open model weights from Hugging Face; inference is local after loading. Existing database-server or third-party logging settings are outside this module's scope.

## Run locally

From the repository root:

```bash
git switch feature/hybrid-rag
git pull --ff-only origin feature/hybrid-rag
cd backend
../../venv/bin/python -m unittest test_local_reranker -v
../../venv/bin/python local_reranker.py
```

The smoke benchmark requires your existing local PostgreSQL data and cached model or network access for its first download. It warms both models before measuring a single pass per synthetic question. It compares RRF-only selection with reranked selection from the same retrieved candidates under identical selection budgets. Use chunk IDs to inspect the public news evidence locally. The output is not a validated accuracy or production latency benchmark.

## Next steps and acceptance criteria

1. Build a labeled evaluation set with exact-entity, paraphrased, multi-hop, unsupported, unrelated and time-sensitive questions. Label relevant chunk IDs and evidence sufficiency before tuning.
2. Compare V1, V2, hybrid RRF and reranked hybrid with Recall@k, Precision@k, MRR, nDCG@k, context token counts, and warm/cold end-to-end latency over repeated runs.
3. Calibrate an evidence gate: cross-encoder scores (often logits) are not calibrated probabilities. Good relative rankings and high scores are not proof that a passage answers a question.
4. Evaluate rejection and web fallback for missing evidence, and compare actual paid API usage separately with explicit test consent.
5. Integrate with the live chatbot only after quality, latency, privacy, and regression tests pass. Keep the existing research engine as a fallback until then.

Reranking can improve ordering but cannot retrieve evidence absent from the candidate pool. It adds local computation; latency and relevance improvements must be measured, not assumed. The MS MARCO model is a general English passage-ranking model, so technology-domain and multilingual performance need evaluation. Long query/passage pairs may be truncated at the model's 512-token input limit.

## Technical references

- [Sentence Transformers — CrossEncoder usage](https://sbert.net/docs/cross_encoder/usage/usage.html)
- [Sentence Transformers — Retrieve & Re-Rank](https://www.sbert.net/examples/sparse_encoder/applications/retrieve_rerank/README.html)
- [MS MARCO MiniLM L6 v2 model card](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2)
