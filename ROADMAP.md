# Development Roadmap

## Complete before 24 December

- [x] RSS ingestion, classification and AI article summaries
- [x] PostgreSQL, local 384-dimensional embeddings, article retrieval and research assistant
- [x] Backend consolidation, import safety and privacy-focused logging
- [x] Local query routing, content cleaning, semantic chunk retrieval, V2 index and comparative benchmark
- [x] Hybrid keyword and vector search, reciprocal rank fusion and local cross-encoder reranking (feature branch)

## 24 December feature branch

- [x] Experimental score-based evidence gate and read-only five-way benchmark
- [x] Optional query-routed research, bounded external research and streamed answers
- [x] Incremental V2 indexing and operator-controlled, budgeted news refresh
- [x] Article detail endpoint, contextual previews, selected-text chat, safe Markdown subset
- [x] System/light/dark preferences, local device read-aloud, automatic indexed-feed polling
- [x] Bounded conversation context in memory only, with no server-side history persistence
- [x] Offline unit/integration tests and handover documentation

## Validation and release gates (not yet complete)

- [ ] Label representative retrieval queries and assess relevance, recall, rejection and score thresholds
- [ ] Run real PostgreSQL and model benchmarks on a representative corpus; verify quality and latency
- [ ] Test live GPT-6 Luna streaming and compare baseline versus experimental actual API tokens with explicit budget
- [ ] Install/check Next.js dependencies, build and test desktop/mobile GUI, theme, read-aloud and accessibility
- [ ] Test refresh dry run, guarded ingestion, incremental indexes, outdated and failed feed handling
- [ ] Security and deployment review: authentication, rate limiting, provider data handling, CORS, secrets, backups, observability and monitoring
- [ ] Promote experimental RAG only after regression tests and joint review by Robin and Saumya
- [ ] Pilot users, feedback, launch readiness and production hosting

See [handover](docs/DEVELOPMENT_HANDOVER_2026-12-24.md).

## Private beta implementation candidate

- [x] Additive schema bootstrap and read-only schema readiness
- [x] Database-wide paginated news search, saved-article lookup and company context rail
- [x] Shared invitation key, bounded chat request size and rolling single-process limits
- [x] Same-origin loopback beta container configuration and secret-free CI configuration
- [x] Operator instructions and explicit launch acceptance checklist
- [ ] Verify real CI, container startup, local database compatibility and live provider behavior
- [ ] Deploy only after jointly reviewing security, provider handling, pilot results and hosting choices

See [beta launch handover](docs/BETA_LAUNCH.md).

## Public launch preparation

- [x] Digest-only individual pilot invitations, per-invite and global request limits
- [x] Added desktop/mobile viewport browser smoke checks using synthetic articles and mocked chat
- [x] Fixed top-five ranking metric cutoff and added regression tests
- [x] Added Python dependency checks and known-vulnerability auditing to CI
- [ ] Verify the new CI results, resolve advisories and run actual device checks
- [ ] Complete representative labeled retrieval, live token/latency/quality and refresh evaluations
- [ ] Approval of staging infrastructure, durable authentication/limits, privacy/source review and production release

See [public launch gates](docs/PUBLIC_LAUNCH_CHECKLIST.md).

## End-to-end release candidate (implementation)

- [x] Opt-in database-backed request quotas; fail closed on storage failure
- [x] Continuous news worker profile with persistent daily analysis reservations, rotating feeds, negative classification cache and incremental indexing
- [x] Bounded synthetic live model benchmark, streaming latency and actual usage instrumentation; dry run by default
- [x] Human retrieval review template and calibration/held-out score screening
- [x] Explicit no-store request settings, bounded web calls and selective extraction
- [x] Public HTTPS edge candidate, aggregate gateway protection and disposable backup/restore drill
- [ ] Verify latest CI, explicit local/staging migration, real device and provider tests
- [ ] Independent relevance labels, source/answer quality, live freshness and operating cost validation
- [ ] Founder-approved hosting/domain, provider controls, public product/rights/privacy/security and go/no-go

See [release operations](docs/RELEASE_OPERATIONS.md).

## Final release checks — follow-up

- [x] Latest preceding CI run 51635512316 green on all three jobs, including disposable PostgreSQL ingestion, browser smoke and bounded read-only traffic
- [x] Local launcher and read-only refresh diagnosis
- [x] Frozen labeled synthetic RAG quality benchmark; new coverage lexical candidate experiment off by default
- [x] Actual MiniLM and cross-encoder evaluation on a frozen synthetic corpus (CI 51636933595); strict default retained
- [x] Front page ordered by importance and recency, page addresses, kept reading place, story questions in chat, link previews and home-screen icon
- [x] Database checks at 50,000 synthetic stories: feed, search and AI retrieval stay under one second
- [ ] Independent founder labels on the real news corpus and held-out relevance evaluation
- [ ] Live-model, live-source and actual-device validation plus founder-approved staging/public operation

## Limited-free public target (24 December 2026)

- [x] Public access with signed 24-hour session cookies and durable admission quotas
- [x] Shared global and per-session limits, bounded completions, no planner call when web is disabled
- [x] Independent public HTTPS deployment overlay and operator instructions; no paid hosting purchased
- [x] Private quota pruning command and anonymous-session UX disclosure
- [ ] Real HTTPS browser, live provider, news freshness and full staging acceptance on approved host
- [ ] Cofounder, publisher rights, privacy/terms and operational sign-off before public exposure

See [Public free launch](docs/PUBLIC_FREE_LAUNCH.md).

## Answer quality and launch pages (29 December 2026)

- [x] Publication dates, recency ranking and a relevance cutoff for answer evidence
- [x] Headline-only labels; fair rotation across nine news sources
- [x] Story addresses, sharing, sitemap and robots rules
- [x] Draft privacy and terms pages; per-visitor gateway limits
- [ ] Calibrate the relevance cutoff on labeled questions against the real corpus
- [x] All nine feeds confirmed with live data
- [x] 25 live questions checked on 34 fresh stories; topic and company labels added to news search
- [ ] Review usage terms for all sources
- [ ] Review of the privacy and terms text
