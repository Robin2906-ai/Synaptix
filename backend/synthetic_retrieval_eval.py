"""Frozen, original synthetic tech corpus. Real models + SQL; no paid services.

Default is a dry run. --apply creates session-local temporary tables only,
uses the configured pgvector DB but never reads/writes existing article rows,
and may download the already configured public model weights.
"""
import argparse
import json
import math
import os
import statistics
import time

# Stable identities rather than IDs from any personal news corpus.
DOCS = (
    (1, "CUDA parallel computing", "NVIDIA CUDA is a programming platform for running parallel workloads on GPUs. A kernel is launched across threads grouped into blocks; the GPU schedules these blocks across processing units. CUDA supports numerical computing and neural network training."),
    (2, "Compute Express Link", "CXL is an interconnect standard that supports coherent access to memory among processors and attached devices. A memory expander can provide additional capacity. Cache coherence helps devices agree about the values held in memory."),
    (3, "Processing in memory", "Samsung explores processing-in-memory (PIM) architectures that perform certain operations close to stored data. Reducing transfers between memory and compute can lower latency and energy use in suitable applications."),
    (4, "Memory safety in Rust", "Rust uses ownership, borrowing and lifetimes to prevent many memory errors without a garbage collector. Safe Rust enforces access rules at compile time, helping prevent dangling references and data races."),
    (5, "Context in language models", "Large language models process tokens in a context window. Attention uses key and value representations, often cached during autoregressive inference. Persistent user memory is a separate application feature, not the same as the KV cache."),
    (6, "Semiconductor lithography", "Lithography transfers circuit patterns onto semiconductor wafers. Extreme ultraviolet tools use short-wavelength light to expose fine structures. Subsequent etching and deposition help manufacture integrated circuits."),
    (7, "Training versus inference", "Neural network training updates model parameters using examples and optimization. Inference uses the learned parameters to produce outputs. Training usually requires gradient calculations; inference does not update weights in ordinary deployment."),
    (8, "Password authentication", "Multi-factor authentication requires more than one type of proof. Passwords alone can be stolen, while security keys can provide phishing-resistant authentication when implemented with an appropriate protocol."),
    (9, "Database embeddings", "Vector embeddings represent items as numerical arrays. Cosine similarity compares directions in vector space. Retrieval augmented generation finds relevant passages before a language model generates an answer."),
    (10, "CPU caches", "A processor cache stores recently or frequently used data close to CPU cores. L1 caches are small and fast, while larger cache levels provide more capacity. Cache misses require fetching data from a slower level."),
    (11, "Cloud resource allocation", "Cloud computing providers offer compute, storage and networking on demand. Autoscaling adjusts resource capacity as workload changes. Customers may pay according to resource consumption or reserved capacity."),
    (12, "GPU memory bandwidth", "Graphics processors rely on memory bandwidth to move data between compute units and memory. High bandwidth memory uses stacked memory chips and wide connections to deliver data to suitable accelerators."),
)
# The explicit labels are authored before measuring; no threshold tuning.
# Ambiguous concepts and absent evidence are included as hard negatives.
CASES = (
    ("S01", "Explain NVIDIA CUDA architecture", (1,)),
    ("S02", "What is CXL memory expansion technology?", (2,)),
    ("S03", "Explain Samsung PIM energy efficiency", (3,)),
    ("S04", "How does Rust prevent memory safety errors?", (4,)),
    ("S05", "How do large language models cache attention keys and values?", (5,)),
    ("S06", "What does EUV lithography do in chip manufacturing?", (6,)),
    ("S07", "Compare neural network training and inference", (7,)),
    ("S08", "Why use phishing-resistant multi-factor authentication?", (8,)),
    ("S09", "How does retrieval augmented generation use vectors?", (9,)),
    ("S10", "Explain CPU L1 cache and cache misses", (10,)),
    ("S11", "How does the cloud scale compute resources?", (11,)),
    ("S12", "How do GPU accelerators move data from stacked memory?", (12,)),
    ("S13", "How to make chocolate cake?", ()),
    ("S14", "What are the rules of professional tennis?", ()),
    ("S15", "What is the exact clock speed of the fictional Aurora Z9 chip?", ()),
    ("S16", "Who won the fictional Cedar Cup football tournament in 2099?", ()),
)


def score(rows, relevant):
    ids = list(dict.fromkeys(row["article_id"] for row in rows))[:5]
    expected = set(relevant)
    if not expected:
        return {"correct_rejection": not ids, "accepted_without_evidence": bool(ids)}
    hits = [int(i in expected) for i in ids]
    ideal = sum(1 / math.log2(rank + 2) for rank in range(min(5, len(expected))))
    return {"recall_at_5":sum(hits)/len(expected),
            "mrr":next((1/(i+1) for i, hit in enumerate(hits) if hit),0),
            "ndcg_at_5":sum(hit/math.log2(i+2) for i,hit in enumerate(hits))/ideal,
            "incorrect_acceptance":bool(ids) and not any(hits)}


def aggregate(records):
    output = {}
    for tag in sorted({record["strategy"] for record in records}):
        rows = [r for r in records if r["strategy"]==tag]
        metrics = {}
        for name in ("recall_at_5","mrr","ndcg_at_5","correct_rejection","accepted_without_evidence","incorrect_acceptance"):
            vals = [r["scores"][name] for r in rows if name in r["scores"]]
            metrics[name] = {"mean":round(statistics.mean(vals),4),"n":len(vals)} if vals else None
        output[tag] = {"median_ms":round(statistics.median(r["elapsed_ms"] for r in rows),2),
                       "context_tokens":sum(r["context_tokens"] for r in rows),**metrics}
    return output


def evaluate(*, apply=False):
    if not apply:
        return {"mode":"dry-run","documents":len(DOCS),"cases":len(CASES),"paid_api_calls":0,
                "database_access":False,"model_downloads":False}
    import psycopg
    from psycopg.rows import dict_row
    from openai_config import load_project_env
    from local_embeddings import get_embedding_model, EMBEDDING_MODEL_NAME
    from local_reranker import get_cross_encoder, rerank_candidates, select_context, MODEL_NAME
    from hybrid_retrieval import semantic_search, keyword_search, reciprocal_rank_fusion
    from evidence_validator import validate_evidence
    from chunk_retrieval import get_query_embedding
    from chunking_engine import get_tokenizer
    load_project_env()
    model = get_embedding_model()
    cross = get_cross_encoder()
    tokenizer = get_tokenizer()
    inputs = [title + "\n" + text for _,title,text in DOCS]
    vectors = model.encode(inputs, normalize_embeddings=True, show_progress_bar=False)
    cross.predict([("warmup", "synthetic passage")], show_progress_bar=False)
    records = []
    with psycopg.connect(os.getenv("DATABASE_URL","dbname=technews"), row_factory=dict_row, connect_timeout=5) as conn:
        # Never change persistent relations. Explicit pg_temp inserts, temporary
        # tables shadow only within this connection and are dropped on rollback.
        try:
            with conn.cursor() as cur:
                cur.execute("SET LOCAL search_path TO pg_temp, public")
                cur.execute("CREATE TEMP TABLE articles (id integer PRIMARY KEY,title text,source text,url text,category text,is_tech boolean) ON COMMIT DROP")
                cur.execute("CREATE TEMP TABLE article_chunks_v2 (chunk_id integer PRIMARY KEY,article_id integer,chunk_index integer,content text,token_count integer,embedding vector(384)) ON COMMIT DROP")
                for (idx,title,content), full, vector in zip(DOCS,inputs,vectors):
                    vector = [float(x) for x in vector]
                    if len(vector)!=384 or not all(math.isfinite(x) for x in vector) or not any(vector):
                        raise ValueError("Invalid fixture embedding")
                    cur.execute("INSERT INTO pg_temp.articles VALUES (%s,%s,'Synthetic corpus',%s,'Technology',TRUE)", (idx,title,f"https://example.invalid/synthetic/{idx}"))
                    cur.execute("INSERT INTO pg_temp.article_chunks_v2 VALUES (%s,%s,0,%s,%s,%s::vector)", (idx,idx,full,len(tokenizer.encode(full,add_special_tokens=False)),"["+",".join(map(str,vector))+"]"))
                for case_id, question, relevant in CASES:
                    start = time.perf_counter()
                    semantic = semantic_search(cur,get_query_embedding(question))
                    semantic_ms = (time.perf_counter()-start)*1000
                    for relaxed in (False,True):
                        prefix = "coverage" if relaxed else "strict"
                        started = time.perf_counter()
                        lexical = keyword_search(cur,question,relaxed=relaxed)
                        candidates = reciprocal_rank_fusion(semantic,lexical)[:20]
                        fusion_ms = semantic_ms+(time.perf_counter()-started)*1000
                        ranked = rerank_candidates(question,candidates,model=cross)
                        decision = validate_evidence(ranked)
                        gated_ms = semantic_ms+(time.perf_counter()-started)*1000
                        for strategy, selected, elapsed in ((prefix+"_hybrid",select_context(candidates),fusion_ms),(prefix+"_gated",decision.chunks,gated_ms)):
                            records.append({"case_id":case_id,"strategy":strategy,"selected_ids":[r["article_id"] for r in selected],
                                            "context_tokens":sum(r["token_count"] for r in selected),"elapsed_ms":round(elapsed,2),"scores":score(selected,relevant)})
        finally:
            conn.rollback()
    return {"mode":"live-local-models","embedding_model":EMBEDDING_MODEL_NAME,"reranker":MODEL_NAME,
            "documents":len(DOCS),"cases":len(CASES),"records":records,"aggregate":aggregate(records),
            "paid_api_calls":0,"persistent_database_writes":0,"limitations":"Synthetic labels only; not production corpus quality or factual verification."}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply",action="store_true",help="Run actual local models against only temporary fixture tables")
    args=parser.parse_args()
    try:
        result=evaluate(apply=args.apply)
    except Exception as error:
        # No raw DB error, prompts or provider credentials in logs.
        print(json.dumps({"status":"failed","error_type":type(error).__name__}))
        return 1
    print(json.dumps(result,indent=2))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
