# Synaptix end-to-end release candidate: operator handover

Robin and Saumya · 24 December 2026

This work prepares the remaining controllable parts of release: bounded live
evaluation, score calibration, automated continuous news collection, durable
chat throttling, a staged HTTPS edge and a database recovery drill. It does not
activate providers, change the existing Mac database, provision a server or
open a public website. Keep the release branch separate until its checks pass.

## 1. Local migration and smoke check

From the repository backend, run `python db_setup.py --check` to inspect the
existing schema. For the new operational tables, first make and verify a local
backup outside Git; explicitly run `python db_setup.py --apply` only after review.
This is additive SQL. It creates operational tables and indexes; it does not
drop articles or change the 384-dimensional embeddings.

Use `SYNAPTIX_CHAT_LIMIT_STORAGE=postgres` in the private environment to enable
cross-process quotas. Old databases without the operational tables will fail
the readiness check until bootstrapped. Admission fails closed if PostgreSQL is
unavailable. The default is still memory-based on local installations.

The database-backed limiter stores random request lease IDs, timestamps, optional
invitation SHA-256 digests and in-flight expiration only. It never writes questions,
search terms, conversations, answers, IP addresses, names or raw bearer tokens.
These are private, pseudonymous operational metadata, not content. Rows older
than 24 hours are pruned on admission and by the continuous worker; if the system
is idle they remain until a maintenance run. Active leases expire after 30 minutes
for crash recovery; do not allow requests longer than this without lease renewal.
The limiter is not a dollar cap. All nodes must use the same PostgreSQL database.
Provider-side spending limits remain essential. Keep the setting off if even
this limited operational metadata is unacceptable.

## 2. Live news ingestion, disabled by default

### Troubleshoot the existing Mac installation

The frontend only polls stored articles. It does not collect RSS or spend tokens.
On the review branch, run these from `technews-frontend/backend` with the
existing virtual environment:

```bash
../../venv/bin/python refresh_news.py --check
# Optional RSS-only source probe: no OpenAI/Tavily, no database writes.
../../venv/bin/python refresh_news.py --check --probe-feeds
```

The first command reports the presence (not value) of the provider key, configured
model, and missing schema identifiers. It never prints a DSN, requests LLM
inference, downloads models, or fetches RSS. The optional probe fetches the fixed
publisher feeds, reporting aggregate availability and recent valid entry counts.
A green probe is not a guarantee of later paid classification success.

If operational schema is incomplete, back up the **actual configured database**
(not an assumed database name), verify the backup and review the additive SQL.
Then explicitly run `../../venv/bin/python db_setup.py --apply` and recheck with
`../../venv/bin/python db_setup.py --check --operational`.

Start a bounded real refresh first:

```bash
../../venv/bin/python refresh_news.py --apply --max-ai-calls 8 --max-age-hours 72
```

Inspect counts for feed errors, old/invalid stories, duplicate stories, attempted
AI calls and newly inserted articles. Zero new stories can be normal; no repeat
call is needed for URLs already stored. Bad classifier JSON is rejected, valid
articles are committed individually, and later failures cannot undo earlier
inserts. Inputs are bounded and non-HTTP, credential-bearing and substantially
future-dated entries are rejected. Keep the existing API/frontend running. Alternatively, after stopping previous services, use `bash scripts/run_local.sh --news` from the repository root to supervise all three processes in one terminal. The launcher checks both local ports and the operational schema before starting the worker. Use `--news --plan` for a no-network dry run.

Once verified, stop that command if it is still running and start the continuous
worker in a dedicated terminal:

```bash
SYNAPTIX_ENABLE_AUTO_REFRESH=1 ../../venv/bin/python refresh_news.py --apply --continuous --interval-minutes 15 --daily-ai-budget 144 --max-ai-calls 6
```

The schedule and cap are example operator choices, not a guaranteed number of
articles. Explicit enablement and the operational schema are required before
any paid work. The worker exits rather than beginning another cycle on a lost
lock connection. `/health/news` now checks whether the database advisory lock
is held, so a stopped worker no longer masquerades as active; it separately
reports the last cycle status and last successful refresh time. Local terminal
operation ends when the Mac sleeps or the process stops. The later staging
container can provide an always-on worker; no public hosting has been activated.


The worker supports rotating source priority, public URL-hash rejection caching
for seven days, automatic incremental embedding updates and a UTC-day reservation
counter that survives restarts. It reserves one slot just before each actual
analysis attempt and releases the daily allowance gradually across the UTC day.
It does not refund ambiguous attempts after an error or crash. The
budget covers scheduled article analysis invocations, not all other scripts,
chat, provider billing, or API retries. Check actual provider usage separately.

Preview without network, model or DB access:
```bash
cd backend
python refresh_news.py --continuous --daily-ai-budget 24 --max-ai-calls 4
```

For an approved isolated staging database, bootstrap first, set the private
`.env.beta` values including a valid OpenAI key and
`SYNAPTIX_ENABLE_AUTO_REFRESH=1`, then explicitly start the Compose news profile:
```bash
docker compose --env-file .env.beta --profile news up -d news-worker
```
Default reservation: at most 24 analysis invocations per UTC day, batches
of up to four every 30 minutes. To stop: `docker compose --env-file .env.beta
--profile news stop news-worker`. If daily budget is exhausted the worker still
checks feeds and incrementally indexes existing articles; it makes no additional
analysis calls. A failed cycle reports only its exception type and retries at
the configured interval. Default Compose startup does not start this worker. Check `/api/health/news` at
the gateway for aggregate worker status, latest indexed publication time,
recent story count and last completed/successful cycle. This reports no
questions, sources' private credentials or user information.

## 3. AI speed and accuracy evaluation

All active Chat Completions calls explicitly request `store=False`. This is not
a guarantee of zero provider-side retention: abuse monitoring, provider policies
and contract settings still need separate review. No conversation data is
persisted by Synaptix. In experimental research, short search excerpts are
enriched only for up to four top candidates; the baseline route is retained for
comparison. Tavily calls have explicit 15-second request timeouts. Enable
`SYNAPTIX_WARM_LOCAL_MODELS=1` in staging to prewarm the embedding model and,
when experimental research is enabled, the reranker during API startup.
This is opt-in because it may download local model weights; there are no paid
provider calls or database operations in prewarming. Model loading is serialized
within each process to avoid simultaneous duplicate initialization.

Preview the synthetic-query benchmark:
```bash
cd backend
python release_evaluation.py --max-questions 3
python release_evaluation.py --group freshness --max-questions 2 --strategies baseline optimized stream
```

Only after choosing an API-call budget and checking local model/index readiness,
add `--apply`. Add `--allow-web` separately to permit Tavily calls; without it,
the comparison is not a live freshness evaluation. Each selected strategy/case
has at most one planner and one generator invocation; failed calls can still
cost money. No outputs or questions are written to files. Numeric results include
actual SDK usage, cached input, reasoning and generated tokens, estimated USD
at configured rates, total latency, streaming time to first visible text, and
unresolved citation counts. Missing usage is unavailable, not zero. Estimated
USD is not the provider invoice; Tavily credits are not included. Citation number
validity is not proof of factual support.

For independent retrieval review, both founders inspect the same frozen corpus:
```bash
python review_retrieval.py --max-questions 8 --ids T01 T02 T03 T04 O01 O02 O03 O04
# Explicitly read the database and local model; no OpenAI/Tavily calls:
python review_retrieval.py --review --max-questions 8 --ids T01 T02 T03 T04 O01 O02 O03 O04
```
The second command prints public indexed snippets to the operator terminal and
an unjudged JSON template to stdout. Copy only the JSON template to the ignored
`benchmark_evidence_labels.local.json` file. Label each candidate as relevant
or not; mark whether the *corpus* contains sufficient evidence independently of
candidate scores. Omitted candidates are not known to be irrelevant. Compare
Robin's and Saumya's judgments, resolve disagreements and keep the held-out
cases separate. Then:
```bash
python calibrate_evidence.py benchmark_evidence_labels.local.json
```
This reports screened candidate metrics and a calibration recommendation, not
a production setting or a proof of factual correctness. A missed evidence case
and a false acceptance can both occur if only irrelevant passages are returned.
The four-case-per-split minimum is only a smoke-test floor; expand the set
before claiming quality. Review actual answers in the app against original sources.

## 4. Staging and deployment template

The base Docker stack stays loopback-only. A separate `compose.production.yaml`
adds an optional Caddy HTTPS edge on ports 80/443, enforces individual invite
digests and PostgreSQL quotas, and retains the private backend/database network.
The API gateway also has aggregate request/concurrency limits without indexing
IP addresses. Public readers can browse news; chat remains invitation-only.
No public registration, payments or account storage has been introduced.

**Do not run the public edge until Robin and Saumya approve hosting, domain,
TLS contact, provider spend controls, security/privacy and publisher rights.**
A real domain must resolve to the approved host and its firewall must allow
certificate validation. Populate the private environment with the domain,
TLS contact email, invitation digests, database password and server-only
provider keys. Validate before starting:
```bash
docker compose --env-file .env.beta -f compose.yaml -f compose.production.yaml --profile public-edge config --quiet
```
After release approval, the deployment command is:
```bash
docker compose --env-file .env.beta -f compose.yaml -f compose.production.yaml --profile public-edge up -d
```
No domain or hosting has been selected or actually exposed. Protect the Caddy
certificate data volume. Nginx access logs are disabled and the edge discards
its own logs to avoid content leakage; monitor aggregate health and resource
usage separately. A deployment-grade independent security review and load test
remain necessary.

## 5. Backup and recovery

The CI recovery drill dumps only its disposable database, omits operational
quota/rejection row data, restores into a new disposable database and checks
row counts. It never touches the Mac database. For production, create encrypted
backups outside the repository, verify integrity, protect secrets and rehearse
restore into a new separate database before performing a planned switchover.
Do not reset provider quotas when recovering, and never run a destructive
restore against the original database. The backup/restore test does not simulate
the capacity, schema history or recovery time of the real corpus.

## 6. Release responsibilities

- Robin: verify bootstrap on a backed-up local copy, run the budgeted synthetic
  live benchmark and confirm source freshness / worker reliability in staging.
- Saumya: independent relevance labels, answer/citation review, actual iPhone
  Safari/read-aloud/accessibility testing, product feedback.
- Both: decide staging host/domain, pilot consent and privacy disclosures,
  publisher rights, provider retention and spend limits, recovery objectives,
  security review, public registration/payment requirements, and release go/no-go.

No percentages of completion or claims of launch readiness are inferred from
unit tests. Use the actual CI run and the checklist as evidence.

### Technical references

- [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data)
- [OpenAI state storage](https://developers.openai.com/api/docs/guides/migrate-to-responses)
- [Tavily search best practices](https://docs.tavily.com/documentation/best-practices/best-practices-search)
- [PostgreSQL advisory lock functions](https://www.postgresql.org/docs/current/functions-admin.html)
- [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https)
- [PostgreSQL pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html)

### Verification checkpoint

CI run [51547114663](https://github.com/Robin2906-ai/Synaptix/actions/runs/51547114663)
passed all three jobs: 188 tests with real SDKs, additive PostgreSQL bootstrap,
cross-instance quota and daily reservation checks, frontend build/lint/audits,
desktop/mobile Chromium smoke, disposable backup/restore and Caddy configuration
validation. PyPI-based audit reported no known vulnerabilities in covered packages;
CPU-specific PyTorch was skipped and requires separate review. The subsequent
model warmup, news health visibility and UI status changes have 194 passing
local offline tests; CI must verify the combined release candidate separately.

### Follow-up release hardening

Search and extraction now filter malformed or unsafe URL records, bound web passage lengths, normalize invalid scores, and ignore extraction results for unrequested URLs. This is input validation, not DNS/redirect validation or proof that a source is accurate. The CI disposable PostgreSQL integration test now exercises an entire refresh cycle (synthetic RSS, classification and embedding fixtures, real SQL), repeated collection, daily quota exhaustion, both vector indexes and the newest-first articles API. It uses no live providers and does not touch the production or Mac database.

### Local API load smoke

From the repository root, `python3 scripts/load_probe.py` previews the read-only request plan. With the local app running, `python3 scripts/load_probe.py --apply --requests 60 --workers 4` reports aggregate per-route p50 and p95 latency, failures and throughput. For the disposable Docker gateway add `--base http://127.0.0.1:3000/api`. The script rejects non-loopback hosts, redirects, unexpected response shapes and excessive request/concurrency parameters. It never uses chat endpoints or paid providers. The CI smoke tests it separately; this is not a substitute for larger representative concurrency, live LLM load, or independent security review.

## Frozen synthetic retrieval evaluation

`backend/synthetic_retrieval_eval.py` defines twelve original technology passages and sixteen fixed relevance questions (twelve positive, four negative). It measures actual configured MiniLM embeddings, PostgreSQL/pgvector semantic and lexical SQL, RRF, local MS MARCO reranking and the experimental evidence gate against pre-authored labels. SQL data lives exclusively in `pg_temp` session tables and the transaction is rolled back; existing news records and indexes are never read or overwritten. No user query, secret, paid-provider call or permanent benchmark file is involved. Model weights may be downloaded on explicit execution.

```bash
cd backend
../../venv/bin/python synthetic_retrieval_eval.py  # dry run
../../venv/bin/python synthetic_retrieval_eval.py --apply  # real local models, temporary SQL tables
```

Reports IDs, recall@5, MRR, nDCG@5, false-acceptance and rejection rates, MiniLM context tokens and latency. It compares strict keyword matching with the new coverage-based candidate experiment, both before and after the same evidence gate. Neither this small controlled fixture nor passed automated tests prove performance on the real evolving publisher corpus. `SYNAPTIX_RELAXED_KEYWORDS=1` is deliberately opt-in; promote it only after independent real-corpus labels and regression review. The previous default remains in place.

## Limited-free public release target

Use the independent [public free launch overlay and runbook](PUBLIC_FREE_LAUNCH.md).
It requires durable quotas, a private signing key and approved HTTPS host. The
existing invitation overlay is unchanged. For idle quota retention use
`python quota_maintenance.py --apply` on the intended deployment only, or the
container command in the runbook. No provider calls are made by this maintenance
command.
