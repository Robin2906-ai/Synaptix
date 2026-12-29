# Synaptix — limited-free public release candidate

**Owners:** Robin Bavarva and Saumya Shah  
**Decision:** limited free public access on an existing, approved server; no paid
hosting purchase. This is a deployment template and validation plan, not a live
deployment or certification. Keep the existing private Mac database unchanged.

## 1. User experience and operational limits

- Anyone using the public site may read indexed technology news, search, preview
  sources, and use the reader. The AI assistant uses a temporary anonymous session.
- The initial default is one AI request per minute, three per rolling 24 hours
  per session, one concurrent request per session, and a shared maximum of
  60 accepted AI requests per rolling 24 hours, eight per minute, two concurrent.
  Up to 40 distinct newly admitted session passes per rolling day.
- No sign-up, password, email, IP address or conversation storage is required
  by this implementation. The secure HTTP-only, same-site cookie expires after
  24 hours; the database stores its digest, request lease IDs and timestamps for
  limits. An erased cookie can obtain a different pass until global caps are
  exhausted. This is session-based access, not identity verification or a
  strict allowance per human. Deliberate abuse can exhaust the shared budget.
- The database-backed admission check fails closed if unavailable. Counters
  survive restarts. The backend does not silently fall back to memory quotas.
- Default public AI invokes GPT-6 Luna directly and skips the paid research
  planner when web research is disabled. Generation is bounded to 2,500
  completion tokens per response. If external research is explicitly enabled,
  its plan is limited to 700 completion tokens and at most two search queries,
  five results each, six web sources, two page extractions. Actual token use
  includes input and reasoning; these are request ceilings, not billing caps.
- Start with baseline retrieval; experimental routing, reranking and streaming
  require separate real-corpus and provider evaluation. Indexed news is the
  initial source of current information. No claim is made that every answer is
  live or factually verified.
- News collection is separately bounded and disabled by default until the
  approved operator enables the worker. After staged validation, the suggested
  schedule is up to four analyses per cycle every 30 minutes, 24 per UTC day.
  The UI refreshes the indexed feed each minute while visible.

## 2. Prepare the existing server privately

The operator must provide an existing Docker-capable server, its approved HTTPS
domain, capacity for CPU model inference and persistent storage, and a private
OpenAI key with an appropriate provider spending policy. An isolated deployment
is preferable to running a public site from a personal Mac. Check port availability
and existing services before binding 80/443. Do not buy or create a service on
the basis of this document. Do not share real secrets in Git, chat or screenshots.

After the reviewed release commit is checked out on the server, the guided script
asks for the domain, emails and OpenAI key, generates the other secrets, and
checks the result without starting anything:

```bash
bash deploy/setup_public.sh
```

Once the sign-off in section 3 is complete, `bash deploy/setup_public.sh --start`
asks for confirmation, then builds and starts the site, HTTPS and the news worker.
The rest of this section describes the same setup by hand.


```bash
umask 077
cp -n .env.example .env.public
chmod 600 .env.public
# Generate a distinct random signing key locally; keep the output private.
python3 -c 'import secrets; print(secrets.token_hex(32))'
```

Edit `.env.public` locally. Set a strong unique database password, the real
`OPENAI_API_KEY`, `OPENAI_MODEL=gpt-6-luna`, the generated
`SYNAPTIX_PUBLIC_SESSION_KEY`, approved `SYNAPTIX_DOMAIN` and
`SYNAPTIX_TLS_EMAIL`. Set `SYNAPTIX_CONTACT_EMAIL` to the address
readers should use; it appears on the privacy and terms pages. Leave `SYNAPTIX_BETA_TOKEN` and
`SYNAPTIX_INVITE_TOKEN_HASHES` empty. Keep optional web research, experimental
research and scheduled ingestion off for initial staging. Do not use the test
fixtures' signing key. Never print the resolved Compose config or share it;
`config --quiet` validates without displaying values.

```bash
docker compose --env-file .env.public -f compose.yaml -f compose.public.yaml --profile public-edge config --quiet
```

The public overlay is distinct from the private invitation overlay. Do not
combine `compose.public.yaml` and `compose.production.yaml`. The latter is an
invitation pilot. The browser requires HTTPS for secure session cookies.
Configuration validation does not start or expose services.

## 3. Data, staging and activation

For an existing database, make a private protected backup and rehearse a restore
on a separate staging system first. See [release operations](RELEASE_OPERATIONS.md).
The Compose bootstrap initializes an empty named database volume; it is not a
migration of Robin's Mac database. Never run `down --volumes` or restore over the
live volume. Verify the target database and schema readiness before an explicit
additive bootstrap. Existing article records and 384-dimensional vectors are
preserved by design; fresh deployments must ingest or import approved sources.
An empty new database is not a complete news feed.

Only after host, DNS, access, source rights, privacy, security, provider budget and
acceptance sign-off, the operator can start the HTTPS stack:

```bash
docker compose --env-file .env.public -f compose.yaml -f compose.public.yaml --profile public-edge up -d --build
```

Verify the approved domain in a browser using HTTPS. Check readiness, news
article freshness, search, and cookie issuance. Use a small authorized live
model test budget. Verify the 429 quota response, no chat transcript retained,
valid citations, and a real iPhone Safari session. Confirm DNS and TLS, external
service boundaries, and that DB/backend ports are not internet-accessible.
The Compose gateway is mapped to loopback; Caddy is the explicit HTTPS edge.
Use only when the server's firewall, existing reverse proxies and DNS are ready.

To switch on the continuous news worker **after** real-feed staging validation,
set `SYNAPTIX_ENABLE_AUTO_REFRESH=1` in the private environment and run:

```bash
docker compose --env-file .env.public -f compose.yaml -f compose.public.yaml --profile public-edge --profile news up -d news-worker
```

Check `/api/health/news`. Browser polling alone cannot fetch RSS. To stop the
worker use the same Compose files and `--profile news stop news-worker`.

## 4. Privacy, security, and spending safeguards

- No user prompts, generated searches or answers are written to application logs
  or a conversation database. Provider requests use `store=False` for direct
  OpenAI generation; this is not a promise of zero provider retention. External
  web research transfers generated queries to its provider when enabled.
- Quota digests/timestamps are not anonymous in a legal sense; treat them as
  private operational information. Keep request/access logs disabled or scrubbed
  at every upstream layer, not just the supplied gateway. Prune expired lease
  metadata on admission and worker runs. If the worker is disabled, schedule
  the following hourly using the server's existing scheduler (no new service
  purchase), after verifying the command in staging:

```bash
docker compose --env-file .env.public -f compose.yaml -f compose.public.yaml exec -T backend python quota_maintenance.py --apply
```

- No conversation content in backups; exclude transient quota tables/rows from
  data backups following documented operations. Protect and restrict all
  operational data. Cookie deletion or rotating the signing key does not erase
  earlier quota rows until expiry/pruning; key rotation invalidates passes.
- The free limits cap admissions, not exact dollars. Configure independent
  provider billing safeguards, tightly restrict the key, monitor paid request
  counts/tokens, and have a kill switch. Emergency stop the edge and news
  worker (if running); stop the backend to halt admissions and remove/rotate
  credentials using the provider console if needed. Requests already sent
  may still incur costs. Existing usage and expired leases are not reset by
  deleting volumes.
- Public access remains vulnerable to automated abuse of free passes, aggregate
  denial-of-service, provider outages, inaccurate model output and malicious
  content. Consider stronger abuse prevention or authenticated accounts if
  a genuine per-user allowance is needed. The per-visitor and shared gateway limits are
  a starting point, not unlimited traffic capacity or a full DDoS solution.
- Required disclosures, publisher usage rights, privacy/terms, external
  processors and data handling need appropriate review before public launch.
  The engineering implementation is not a legal opinion or compliance claim.

## 5. Go/no-go and joint ownership

| Owner | Acceptance evidence |
|---|---|
| Robin | Exact commit CI green; real DB backup/restore and migration; private provider config; bounded live answers; automatic worker freshness; p50/p95 latency and reported tokens |
| Saumya | Independent corpus relevance judgments; citation and beginner-explanation quality; phone/desktop accessibility and read-aloud; review of free-tier UX, notices and limitations |
| Both | Staging feedback; approved publisher/source usage, privacy and terms review; hosting/domain and monthly budget; rollback; explicit production go/no-go |

Current results on controlled data are in [Benchmark](../BENCHMARK.md) and
the [handover](DEVELOPMENT_HANDOVER_2026-12-24.md). Do not use them to claim
real-user answer accuracy, cost savings or a guaranteed production SLA.
