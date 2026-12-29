# Synaptix — private beta engineering and operator handover

**Project owners:** Robin Bavarva and Saumya Shah  
**Checkpoint:** 24 December 2026  
**Status:** implementation candidate; actual environment integration and release acceptance outstanding.

## What has been implemented

- RSS collection, AI classification and beginner-friendly briefings, company and technology metadata, original-source links.
- PostgreSQL storage, local 384-dimensional article vectors and V1/V2 chunk indexes; semantic and keyword retrieval, RRF, optional local cross-encoder scoring, experimental evidence filter.
- Baseline GPT-6 Luna research and opt-in query-routed research, bounded context, optional Tavily fallback, citation links, transient multi-turn conversation and NDJSON streaming.
- Responsive news, article and chat views, selected-text questions, source preview rail, safe Markdown subset, bookmarks, theme, local-device read-aloud, periodic indexed-feed refresh, database-wide paginated search and old bookmark retrieval without LLM calls.
- Explicit budgeted collection + indexing worker, no automatic paid processing by default.
- Shared beta key or individual digest-only invitations, single-process rolling chat limits, max concurrent requests, bounded request body, sanitized validation and errors, no-store chat responses, readiness and liveness.
- Additive schema bootstrap, a fresh isolated database option, container configuration, reverse proxy, real dependency CI configuration and disposable PostgreSQL integration test.

These are implementation claims, not evidence that the full stack has passed production testing.

## Existing Mac database — preserve it

Do not replace, delete or rebuild the existing database. Keep local secrets outside the Git repo.

From the canonical backend, a read-only schema check is:

```bash
../../venv/bin/python db_setup.py --check
```

Without flags the script performs no DB access. Only after a local backup and review, `db_setup.py --apply` creates missing tables, columns and small indexes transactionally. It does not repair arbitrary existing column/constraint mismatches, change vector dimensions or populate missing articles/chunks. Do not execute the historical schema dump against the live database. Existing DDL may require manual migration, and additive indexes can briefly lock tables. Keep backups encrypted and outside Git; test restoration before launch.

## Isolated Docker beta (optional)

Docker Compose creates a separate named volume, not the existing Mac PostgreSQL database. Docker and internet access are needed for dependency installation and images. Model weights may download at first model use; the cache volume retains them. The initial news database is empty. Do **not** copy actual keys into README, Git, chat or the frontend build.

1. Copy `.env.example` to an ignored `.env.beta`. Use a local secret generator such as `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'` independently for the DB password and beta access key. Put values only into the local file. Set permission `chmod 600 .env.beta`.
2. Leave OpenAI/Tavily keys blank for a feed-only container smoke test; supply them locally only for explicitly budgeted real research. Preserve `OPENAI_MODEL=gpt-6-luna` if available on the configured key.
3. Run `docker compose --env-file .env.beta up --build` from repository root. Open http://localhost:3000. Check http://localhost:3000/api/health/live and /api/health/ready. The proxy maps /api to the backend without exposing database or backend ports. If the Mac dev servers are running, first stop them or change SYNAPTIX_PORT to an available local port.
4. Only for approved news ingestion: inspect a dry run with `docker compose --env-file .env.beta exec backend python refresh_news.py`. Then run a bounded paid cycle, e.g. `docker compose --env-file .env.beta exec backend python refresh_news.py --apply --max-ai-calls 5 --cycles 1`. For a finite scheduled session increase cycles (maximum 48) and set interval minutes. Browser refresh shows stored news; it does not initiate paid ingestion. A production scheduler remains a deployment decision.
5. The beta access key is distinct from the OpenAI API key. Enter the beta key on the assistant page when needed. It is not stored in localStorage. The default local build uses no shared key unless configured.
6. Streaming is on by default. To disable it in Compose, set `SYNAPTIX_CHAT_STREAM=0` and rebuild both services. For separate processes use the same backend flag and build Next.js with `NEXT_PUBLIC_SYNAPTIX_STREAM=0`. To test experimental routing independently, set SYNAPTIX_EXPERIMENTAL_RESEARCH=1 in .env.beta and rebuild. Keep it off until real evaluations show no regression. Use `docker compose ... down` to stop services without deleting the data volume. Never use volume removal commands on valuable data.

Docker files are supplied; the authoring workspace has no Docker daemon. A CI smoke job exercises a separate disposable stack; local Apple Silicon and actual database/provider tests remain acceptance gates.

## Security and privacy boundaries

- The server stores no chat history, raw generated queries or user IDs. The browser stores up to 50 completed exchanges for 24 hours each, public article bookmark IDs and appearance settings; the beta key lives in page memory only. Provider requests necessarily transmit relevant user inputs to OpenAI and search terms to Tavily. Review provider retention and contractual settings before inviting users. No promise of zero provider retention.
- Single-process beta protection supports either a shared key or individual invitation digests with revocation by configuration and restart, not account identity, roles or production authorization. It protects paid chat endpoints; article feed is intentionally readable. Global defaults: 12 accepted chats/minute, 100/rolling day, two concurrent. Per-invitation defaults: 4/minute, 20/day, one concurrent. Configurable ranges are validated. Digest-keyed counters contain timestamps and in-flight counts, reset on restart and do not coordinate across replicas. See [public launch gates](PUBLIC_LAUNCH_CHECKLIST.md) for private invitation creation. One request may make multiple provider calls; financial budgets and upstream quotas remain necessary.
- Request limit: 64 KiB with separate question/context bounds. Database search uses POST, parameterized literal term matching, a five-second query timeout and a maximum page size of 100; it is not an unlimited search index. No automatic OpenAI SDK retry; provider latency, failures, disconnects and possible in-flight charges still exist. Readiness verifies required columns, local vector dimensions and chat configuration, not API key validity, every constraint or retrieval quality.
- The beta gateway binds loopback and has no HTTPS. Do not change to a public bind until secure ingress/TLS, authentication, deployment-specific abuse protection, dependency audit, backup/restore and privacy review pass. Turn off debug logging; do not log requests at the provider or proxy without a reviewed policy.
- Credentials are read from private runtime environment; never inject them into NEXT_PUBLIC variables. The only frontend public flags are nonsecret behavior options. CI contains no production secrets and accesses only a disposable database.

## Verification and release gates

Local authoring-environment checks: 156 Python tests passed with simulated unavailable external SDKs, using real FastAPI test transport; five Node transport tests passed with mocked fetch; all backend Python files compiled; YAML parsed. No paid calls, real RSS requests, model downloads, database writes or production key access were performed in those tests. GitHub CI is configured to run with real packages, frontend build/lint, and a disposable pgvector PostgreSQL service.

First CI run (1086449, #51484990395): backend passed all 156 tests with actual installed SDKs and a successful disposable PostgreSQL bootstrap/idempotence/384-dimensional-vector preservation check. Frontend installed dependencies and passed five transport tests, but compilation failed during TypeScript checking because the legacy Dashboard passed an unsupported NewsCard index prop. The follow-up fixes this mismatch and introduces database-wide search. The initial npm install also reported 14 advisories (8 moderate, 4 high, 2 critical across all dependencies). The audit workflow now reports production and development findings separately; remediation and a clean release audit are mandatory before public deployment.

Second CI run (89154ae, #51485607659): the real Next.js production build passed, and the backend passed its expanded tests and disposable database integration check. ESLint flagged a ref-access pattern in the frontend's card-action factory; this follow-up replaces it with event-handler props. npm audit confirmed a critical dependency advisory in the pinned Next.js release and two high-severity production findings. A separate read-only CI candidate job prepares the npm-recommended patched Next.js 16.5.3 and matching ESLint config, resolves compatible transitive fixes, and verifies the candidate before applying its lockfile. Candidate job (run #51486096972, job 159110206373) passed the production build, ESLint, all six mocked transport checks and production/full npm audits (0 reported vulnerabilities). The verified candidate manifest/lock diff was applied exactly: Next.js and eslint-config-next 16.5.3, compatible transitive updates, unchanged React 19.2.8. The temporary candidate workflow was removed after application. A subsequent CI run verifies the committed lockfile and exercises the isolated container stack without any provider keys. npm audit is a point-in-time known-advisory check, not a penetration test. The Python dependency security review and public deployment gates remain outstanding.

Required before public launch:

| Gate | Acceptance evidence |
| --- | --- |
| Database | Fresh bootstrap and second apply preserve synthetic row and 384-dimensional vector; real existing database read-only check and backup/restore |
| Frontend | Real build and lint; desktop and iPhone Safari/Chrome screenshots; keyboard accessibility, theme, preview, voice and empty/error/loading states |
| Retrieval | Fixed labeled test set covering entities, ambiguity, freshness, out-of-domain and missing evidence; compare recall@k, precision@k, MRR and false acceptance for V1, V2, hybrid and reranked; calibrate score thresholds using held-out examples |
| AI | Live model availability and bounded test calls; measure end-to-end p50/p95, first visible token latency, actual input/output/cached/reasoning tokens, user task success and citation correctness; compare equivalent requests with baseline |
| Ingestion | Fresh source timestamps, duplicate/old/invalid entries, failed feed recovery, paid call cap and incremental index consistency |
| Operations | Deploy staging with HTTPS, no API key exposure, tested workload limits, provider costs/quotas, recovery and rollback, private log policy |
| Product | Robin and Saumya review jointly, private pilot, permissions to use publisher material, appropriate privacy disclosures, feedback and explicit release approval |

### Suggested division of work

Robin: backend, retrieval and operational tests. Saumya: independent relevance labels, UI and accessibility validation, evaluation of answers against original sources. Both review the PR, agree acceptance metrics and decide hosting and a beta budget. These roles are a suggestion, not an assignment.

## Reference documentation

- [Next.js self-hosting](https://nextjs.org/docs/app/guides/self-hosting)
- [Next.js environment variables](https://nextjs.org/docs/app/guides/environment-variables)
- [pgvector documentation](https://github.com/pgvector/pgvector)
- [GitHub Actions billing](https://docs.github.com/en/billing/managing-billing-for-your-products/managing-billing-for-github-actions/about-billing-for-github-actions)
- [OpenAI API documentation](https://platform.openai.com/docs)
- [Sentence Transformers retrieve and rerank](https://www.sbert.net/examples/sentence_transformer/applications/retrieve_rerank/README.html)

These references support design choices; they do not prove Synaptix's relevance, performance or production readiness.
