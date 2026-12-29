# Synaptix public release gates

**Owners:** Robin and Saumya · **Status:** limited-free public release candidate; not public production.

The project remains on the review branch. No live database, production credential,
publisher account or hosting configuration is needed by the automated smoke checks.
No paid model calls are made in those checks. This checklist is an engineering
release plan, not legal clearance or a claim that the product is secure.

## 1. Pilot access and responsible spending

Run `python backend/scripts/create_invitation.py` from the repository root.
It prints a new random bearer token and its SHA-256 digest locally. Share the token
privately with exactly one tester; put **only** the digest in the private `.env.beta`
as a comma-separated `SYNAPTIX_INVITE_TOKEN_HASHES` list (maximum 100). Leave
`SYNAPTIX_BETA_TOKEN` empty. Do not copy tokens to Git, chat, logs, screenshots,
or a public URL. Use HTTPS for any non-loopback environment; the provided Compose
gateway intentionally listens on loopback only. Direct process deployments can
set `SYNAPTIX_DEPLOYMENT_MODE=pilot` to require individual invitations.

The default per-invitation limits are 4 requests/minute, 20/day and one in flight.
Global limits are still enforced. Denials do not charge counters. To revoke access,
remove that digest and recreate the backend. The old shared beta key remains an
alternative for local/private use, not a simultaneous bypass.

The default private beta uses single-process counters, reset on restart.
The optional PostgreSQL limiter survives restarts and is required for public free access. Invitations are not accounts, identity verification, persistent quotas,
or payment enforcement. Keep one backend worker. Before unrestricted public access,
choose a real authentication/abuse-control architecture, use durable distributed
quotas, and configure provider-level billing limits and monitoring. Do not expose
unlimited anonymous paid model routes. The separate public overlay uses signed
24-hour anonymous passes, persistent shared quotas and bounded generation; it
requires operational and privacy review before exposure. Read-only news endpoints still need independent
request protection and load testing for public traffic.

## 2. Engineering checks

| Gate | How to verify | Status / acceptance |
|---|---|---|
| Source, Python, TypeScript and dependency compatibility | CI syntax, unit/API tests, pip check, build, lint | Must pass on exact release commit |
| Known dependency vulnerabilities | npm audit, pip-audit; review skipped or unrecognized packages | Triage findings; audit alone is not a guarantee |
| Docker and API | Disposable PostgreSQL, additive bootstrap, health and unauthorized chat | Must pass; no production DB involved |
| Browser | Chromium desktop and iPhone-sized emulation, real synthetic DB news and search, mocked AI and citations | Must pass; separately test actual Safari/iPhone, keyboard, touch and local audio |
| Live model | Small explicitly authorized set of synthetic questions | Verify citations and actual input/output/reasoning tokens, latency, failures, cancellation |
| Retrieval relevance | Fixed, independently judged corpus; held-out cases | No production switch until quality is demonstrated |
| Content ingestion | Dry run, bounded refresh, failed feed recovery, incremental index | Validate on a copy or staging database before automated refresh |
| Operations | Secret storage, HTTPS, network boundaries, load, alerting, backup/restore, rollback | Exercise in staging before exposure |
| Privacy and publisher rights | Identify all providers and their retention, permission to store full article text (`article_texts`) and send it to the AI provider, content usage permissions, accurate user disclosures | Cofounder review and appropriate qualified review before launch |

## 3. Evaluation: no fabricated quality claims

Stored MiniLM context tokens are not GPT-6 Luna billing tokens. The previous ten-case
benchmark's 57.48% measured context reduction is preliminary, not a measured cost
or answer accuracy reduction. The ranking metric now limits its calculation to
the first five distinct articles. Label unknown cases by omitting them, not by using
an empty list. An empty list means a human determined the corpus has no relevant
evidence. Pool candidates across V1/V2/hybrid/reranked/gated, independently review
article content, and resolve differences. Do not judge only the winning method.

Suggested sequence:
1. Freeze a corpus snapshot and define 30–50 representative synthetic queries:
   company/technology, ambiguous concepts, current news, hypothetical questions,
   cases without corpus evidence, and non-technology queries.
2. Robin and Saumya independently judge relevance and evidence sufficiency before
   looking at system rankings. Save only local test IDs and relevant article IDs
   in ignored `benchmark_labels.local.json`; no actual user questions.
3. Run `python benchmark_hybrid.py --repeats 3 --labels benchmark_labels.local.json`
   from the backend after preparing the local model caches. Compare context
   tokens, median retrieval times, precision/recall/MRR/nDCG and correct rejections.
   Report the number of judged questions and limitations. Recall is only with
   respect to the judged corpus/pool, not the entire web.
4. Tune evidence filtering on a calibration subset, then freeze parameters and
   measure on held-out queries. Investigate false acceptance and false rejection,
   including very recent or unavailable news. Do not tune against held-out labels.
5. On explicit budget approval, measure end-to-end live answers (p50/p95,
   first visible text, provider-reported token counts, source support and
   beginner comprehension) against the legacy path. Use current available sources,
   and record numeric metrics and test IDs, not user conversation content.

## 4. Launch sequence

1. Merge only after required checks and both founders' review.
2. Verify local migration compatibility without modifying the existing database;
   create a protected backup and rehearse restore separately.
3. Set up isolated staging with HTTPS, a small provider budget, private secrets
   and invited testers. Decide hosting and region deliberately.
4. Validate live news refresh, actual mobile experience, relevant answers, and
   recovery. Collect voluntary feedback without retaining conversation text.
5. Complete privacy, provider retention, source rights, access control,
   distributed abuse limits, and production operational review.
6. Agree go/no-go and a rollback plan. Only then open the limited-free public release; registration is not part of this candidate.

### References

- [Playwright Python CI guide](https://playwright.dev/python/docs/ci)
- [PyPA pip-audit](https://github.com/pypa/pip-audit)
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
- [Existing beta launch instructions](BETA_LAUNCH.md)

These references describe techniques and tools; they are not independent validation
of Synaptix or compliance certification.

### Dependency audit finding (run 51543662961)

All 170 backend tests passed with installed SDKs and the disposable database
check passed. The Python advisory scan identified five findings in setuptools
78.1.0; the highest patched version listed by the scan was 84.1.0. The backend
requirements now explicitly require at least that version. A fresh CI run must
verify compatibility and the audit result. The PyPI-based scan could not audit
the CPU-specific PyTorch 2.16.0+cpu wheel; review the PyTorch security advisories
and the exact deployed wheel separately. No zero-vulnerability claim for the
backend is warranted simply because a subsequent PyPI audit succeeds.

Run 51543662961 also passed the full Next.js build/lint/npm checks, the isolated
Docker stack with invitation-digest configuration, and both Chromium desktop and
iPhone-sized browser smoke scenarios. Real database-backed feed/search/preview
and bookmark behavior were exercised with synthetic articles. Chat was mocked
in the browser; the isolated API rejected unauthorized requests with no provider
keys configured. Actual iPhone Safari, live provider behavior, and corpus-specific
answer quality remain separate gates.

## Additional release implementation

See [release operations](RELEASE_OPERATIONS.md) for the opt-in PostgreSQL quota
store, continuous budgeted news refresh, synthetic model usage/latency
evaluation, offline relevance calibration, HTTPS edge template and disposable
database recovery drill. These are candidate changes, not completed live/staging
validation. Retention of limited quota metadata is distinct from conversation
storage. Keep the gate closed until abuse-control and operational review is complete.
The selected target is documented in [Public free launch](PUBLIC_FREE_LAUNCH.md).
