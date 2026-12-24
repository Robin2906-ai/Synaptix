# Synaptix — Development handover

**24 December 2026 | Robin Bavarva and Saumya Shah**  
**Branch:** feature/hybrid-rag  
**Status:** Implemented, offline-tested feature branch. Not a production release.

## 1. Starting point and supporting observations

The working app already had RSS ingestion, PostgreSQL/pgvector, local MiniLM embeddings, a Next.js client, direct GPT-6 Luna API calls, Tavily research, V1 and V2 chunk indexes and RRF-based hybrid retrieval. Its historical V1/V2 ten-question comparison reported a 57.48% reduction in retrieved MiniLM context tokens; this was not a comparison of actual billed OpenAI tokens.

Robin ran the local reranker on his Mac on 24 December. Fourteen tests passed and the model weights loaded successfully. The Hugging Face unauthenticated-download warning is informational.

| Test | Candidates | Selected logit scores | Observation |
|---|---:|---|---|
| Q01 CUDA | 0 | — | Missing local candidates; cannot infer whether the corpus contains the answer |
| Q02 CXL | 1 | 5.0228 | Candidate for review |
| Q03 Samsung PIM | 1 | 8.8831 | Candidate for review |
| Q04 chocolate cake | 0 | — | No local candidates, as expected for this news corpus |
| Q05 memory-safe programming | 3 | 7.6787, -4.1145, -8.5305 | Two comparatively weak matches; reason to test filtering |

Q05 reranking and selection took 134.62 ms on Robin's Mac in that single warm smoke run, versus 21.75 ms for hybrid retrieval. The other nonempty cases took 12.03–17.00 ms for reranking/selection. These are single-run observations, not end-to-end LLM response times. No scores establish factual accuracy or calibrated confidence.

## 2. Implemented architecture

```
Read-only local retrieval:
query -> semantic + keyword -> RRF -> top candidates -> local cross-encoder
      -> experimental evidence gate -> context budget -> grouped citations

Optional experimental answer path:
quick definition -----------------------------> one generation
technical query -> local evidence ------------> generation
                 -> insufficient -> planner -> external research if indicated
current research / hypothetical -> planner + parallel local retrieval
                                -> bounded web research -> generation

Optional streamed client:
POST /chat/stream -> NDJSON status -> visible deltas -> final answer + cited sources
POST /chat        -> existing JSON-compatible answer response (default)

News ingestion (operator-controlled):
RSS -> duplicate/age validation -> bounded AI analysis -> articles
    -> missing legacy embeddings + incremental V2 chunks
    -> frontend polls /articles (no AI calls)
```

## 3. File-by-file changes

| File | Work |
|---|---|
| backend/evidence_validator.py | Experimental local score gate, token selection, grouped article citations; no factual verification |
| backend/benchmark_hybrid.py | V1, V2, hybrid, reranked and gated comparison; repeat timings, optional labeled article-ID judgments and ranking metrics |
| backend/optimized_research.py, query_router.py | Route-specific completion limits, skip unnecessary planner calls, bound external sources, overlap local retrieval and planning; conservative freshness terms |
| backend/research_engine.py | Feature-flagged alternative; baseline remains default; safely parse planner JSON, no raw-query fallback when malformed, web-source failure fallback, shared prompt, streamed visible text, bounded ephemeral conversation context |
| backend/chat_stream.py, api.py | NDJSON stream with no automatic paid retry, sanitized errors and cleanup; read-only article detail endpoint, input/limit bounds |
| backend/news_collector.py | RSS time/size bounds, URL checks, optional age/call limits and counters |
| backend/generate_embeddings.py, update_chunk_index.py | Legacy embedding report and new incremental V2 indexing, 384-d validation and per-article transactions |
| backend/refresh_news.py | Explicit dry-run default, bounded cycles and per-cycle analysis invocation budget, advisory lock, preflight V2 check |
| lib/api.ts, app/page.tsx | Compatible chat client, optional streaming and stop button, article detail fetch, citation previews, reader selection, bounded ephemeral follow-up context, theme control, periodic indexed-feed refresh and freshness state |
| components/ArticlePreview.tsx, ReadAloud.tsx, AnswerMarkdown.tsx, app/globals.css | Responsive article context panel; device-local read-aloud; safe Markdown subset; CSS theme variables and responsive styles |
| backend/test_*.py, scripts/test_chat_client.mjs | Regression tests covering the above, including errors, invalid inputs, privacy and budgets; Node mock transport tests |
| ROADMAP.md, README.md, this document | Updated progress and handover |

Provisional score thresholds are 2.0 per chunk and 3.0 for the strongest candidate on the observed MS MARCO logit scale. A passing candidate is not guaranteed sufficient, relevant, true or current; thresholds must be calibrated using labels before enabling the route by default. Local retrieval failures send the experimental path to planning/general knowledge where appropriate, not a fabricated answer. The current question and quoted selected article context may be processed by external services; only the bounded previous conversation context is passed to the answer generator, not the web planner.

## 4. Verification in this development session

- 139 Python tests passed with installed FastAPI/TestClient and offline import shims for unavailable external SDK packages; database, OpenAI, Tavily, RSS and model calls were mocked or forbidden. Actual dependencies and database must be tested on Robin's Mac.
- Three Node 24 client transport tests passed (fragmented UTF-8 NDJSON, incomplete stream, sanitized API error); Python syntax compilation passed for all backend and script files.
- No live paid API calls, model downloads, database connections or database mutations were performed in this development workspace.
- Full Next.js build and browser visual testing could not be performed because this workspace does not have the repository's installed Node dependencies. Its local Next.js documentation directory was also unavailable; only ordinary client-side React functionality was changed, using the official client-component guidance. Run the commands below locally before merging.

## 5. Safe verification first — no paid calls

From the repository root:

```bash
git switch feature/hybrid-rag
git pull --ff-only origin feature/hybrid-rag
cd backend
../../venv/bin/python -m unittest discover -s . -v
../../venv/bin/python benchmark_hybrid.py --repeats 3
../../venv/bin/python refresh_news.py
../../venv/bin/python update_chunk_index.py
```

The benchmark reads the existing V1/V2 PostgreSQL tables, runs pretrained local models, and prints aggregate counts, scores/IDs and timing; **no LLM calls or program-generated benchmark files**. The first run may download model weights. V2 indexing without the apply flag previews missing articles and can load/download a local tokenizer, but never inserts rows. The refresh worker without the apply flag does not even call RSS or connect to a DB.

For accuracy evaluation, create a **local** JSON file outside Git, e.g. ../../benchmark_labels.local.json:

```json
{"Q01":[123,456],"Q04":[]}
```

The example IDs are placeholders, not actual relevant article IDs. Manually label relevant article IDs from the local database; omit unjudged questions, and use an empty array only for a judged no-evidence question. Run:

```bash
../../venv/bin/python benchmark_hybrid.py --repeats 3 --labels ../../benchmark_labels.local.json
```

Evaluate on held-out labels before changing thresholds. Article-level labels do not establish chunk sufficiency. Compare context-token counts and end-to-end latency separately from real model billing.

From the repository root, verify the frontend with its actual installed Next.js version:

```bash
npm ci
npm run lint
npm run build
node scripts/test_chat_client.mjs
```

The transport script uses Node 24+ built-in TypeScript stripping and mocked fetch; no paid calls.

## 6. Run the existing app

Two terminals:

```bash
# Backend, from repository root
cd backend
../../venv/bin/uvicorn api:app --host 127.0.0.1 --port 8000 --reload
```

```bash
# Frontend, from repository root
npm run dev
```

Open localhost:3000. Existing JSON chat remains available. Check news preview on Explore and chat, citation buttons, select-and-ask in reader, theme cycle (system/light/dark), desktop/iPhone layout, and local-device English voice. If a browser does not report a local English voice, speech is unavailable; the app does not fall back to a hosted speech API. Chat history stays in the current page's memory; up to four previous messages (bounded to 4,000 characters) accompany a generation request and are not submitted to the planner as history. Bookmarks and theme preference alone are stored locally.

## 7. Live experimental tests — explicitly paid

Run a **separate** backend command (stop the existing backend first):

```bash
cd backend
SYNAPTIX_EXPERIMENTAL_RESEARCH=1 ../../venv/bin/uvicorn api:app --host 127.0.0.1 --port 8000 --reload
```

For streamed responses, restart the frontend (separate terminal):

```bash
NEXT_PUBLIC_SYNAPTIX_STREAM=1 npm run dev
```

The existing GPT-6 Luna model and provider stay configured. A quick definition should bypass the research planner; a current-news question should route through research; a hypothetical should allow a larger budget. Streaming model/provider compatibility, actual answer quality and wall-clock improvement still require a real test. Stopping a client request is best-effort; work already sent to the server or provider may incur cost. No automatic retry of a broken stream is attempted by the client.

For actual token/latency comparison, use the existing manual research_engine.py CLI or programmatic benchmark (both generate paid responses). Benchmark CSV logging is opt-in/redacted and excluded from Git; use save_benchmark=False for no file. The experimental character budget is an approximation, not an OpenAI-token cap. Do not equate retrieval savings with API cost savings. To revert to baseline, unset the two experimental environment flags and restart both processes. No schema migration is required for this switch when V2 already exists.

## 8. Fresh news — explicit, bounded operation

Run the preview first. Only with operator approval, enter:

```bash
# One cycle, at most 5 article-analysis invocations (provider retries may differ).
cd backend
../../venv/bin/python refresh_news.py --apply --max-ai-calls 5 --max-age-hours 72
# Optional finite, explicitly chosen session:
# ../../venv/bin/python refresh_news.py --apply --cycles 4 --interval-minutes 30 --max-ai-calls 5
```

A worker session acquires a PostgreSQL advisory lock; it will not run if another worker has the lock or the V2 table is missing. It never deletes or truncates records. Existing indexed V2 articles are not re-embedded or repaired automatically. Non-tech articles skipped on one run may be considered again by a later run; source ordering and duplicate classification cost need monitoring before continuous deployment. The UI polls indexed stories each minute when visible; this does not ingest RSS or invoke a paid API. Only the worker fetches and analyzes new feed material. No worker was started during this development session.

## 9. Privacy and deployment gates

- No secret files, private user prompts, conversation text, raw generated web queries or real database records were added to Git.
- The new modules contain synthetic fixtures only. No raw user conversations are persisted by the app implementation; server logs use counts or exception classes; bookmarked IDs and theme preference remain device-local.
- Existing CLI answer output is an explicit interactive operation. External OpenAI/Tavily processing and provider data-retention controls are separate from Synaptix's own no-history-storage policy.
- Streaming errors do not echo provider exceptions. Browser storage is not used for conversation. Article URLs and citations should still be independently verified.
- Before a public launch: authenticated/rate-limited endpoints, production HTTPS/CORS, abuse protection, dependency lock/audit, secret rotation/scan, database backup/recovery drill, legal review of RSS/scraping/source rights and privacy disclosures, observability without user content, accessibility and mobile QA.
- Current RSS classifications and technology labels remain model predictions; articles may be misclassified. Freshness is limited to feed coverage and operator-run ingestion.
- Evidence gating, route thresholds and external-research heuristics remain experimental. A cross-encoder cannot recover missed candidates (see Q01). It cannot verify facts by itself. A no-evidence condition should trigger research only when appropriate, not claim certainty.

## 10. Joint review for Saumya and Robin

1. Saumya: review UI and selected-text/chat experience, test desktop and mobile, write down four top UX issues.
2. Robin: run the complete local suite, retrieval benchmark and dry-run worker; document any errors without pasting secrets.
3. Together: label relevance before tuning thresholds, agree on minimum quality and maximum latency, review provider usage and safe launch requirements.
4. Review the Git diff and only then promote vetted features to main. Do not merge solely because offline mocks pass.

## 11. References

- [Sentence Transformers: retrieve and rerank](https://www.sbert.net/examples/sparse_encoder/applications/retrieve_rerank/README.html)
- [Cross-encoder model card](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2)
- [OpenAI streaming responses](https://developers.openai.com/api/docs/guides/streaming-responses)
- [Next.js Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components)
- [MDN localService voice property](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesisVoice/localService)

## Follow-up session — reliable automatic news refresh

Robin reported that automatic collection was not working. Identified separation between browser polling and explicit worker enablement, missing operational-schema checks, and stale stored worker status. Added read-only `refresh_news.py --check`, optional RSS-only `--probe-feeds`, operational migration checks, real advisory-lock status, lock connection checks before subsequent cycles, one-shot status recording after schema bootstrap, individual commits for valid news stories, bounded/validated RSS input and strict classifier output validation. Existing stored article/vector data is not rewritten. User Mac/real RSS and GPT-6 Luna ingestion require local verification; automatic collection is still off until deliberately enabled. See [release operations](RELEASE_OPERATIONS.md#troubleshoot-the-existing-mac-installation).

The follow-up session also added provider source URL/record checks and an isolated PostgreSQL integration test running the complete refresh pipeline with synthetic external data. The local follow-up suite passed 207 tests using offline shims; six Node transport tests and Python syntax compilation passed. The previous fully green CI run remains 51548197119; new commit-specific checks must complete before review. A single terminal launch script (`bash scripts/run_local.sh` or `--news`) is available after dependencies and schema preparation. The script was shell syntax and dry-run tested, not exercised with Robin’s personal database or real keys.

## Follow-up — controlled retrieval and public free-tier candidate

The previous CI run 51636933595 passed backend, frontend and isolated container
checks using actual installed SDKs, real PostgreSQL and locally downloaded
MiniLM/cross-encoder weights. On twelve labeled synthetic positive queries and
four negatives, strict hybrid achieved recall@5/MRR/nDCG@5 of 1.0, rejected 4/4
negatives, used 640 MiniLM context tokens and median 7.49 ms retrieval.
Coverage-based hybrid achieved the same quality with 693 tokens and 8.07 ms.
The strict evidence gate returned ten of twelve positives and all four correct
negative rejections (recall@5/MRR/nDCG@5 0.8333; 432 context tokens, 16.87 ms).
Coverage with gating matched quality/tokens (17.41 ms). Retain strict defaults;
a synthetic benchmark is not an independent judgment on evolving real news.
No paid API calls or persistent corpus writes were made by the evaluation.

Robin chose a limited-free public launch and deployment preparation on an
existing server. Added short-lived signed anonymous session cookies, cross-process
per-session/global PostgreSQL quotas, a daily new-pass ceiling, bounded public
model generation, and skipped the planner for local-only news research.
Default public web research and experimental retrieval stay off. Quota metadata
is private and pruned after expiry; no conversation records are added. Added
a separate HTTPS Compose overlay and [public operator runbook](PUBLIC_FREE_LAUNCH.md).
The previous private invitation setup remains available. No server, personal
database, paid provider request, merge to main, or public deployment has been
performed for this work. Both founders must review the release checklist.


## GUI polish — motion and appearance

All ten requested effects use CSS and React without adding an animation library,
paid provider calls, remote animation assets, or new server-side user data.

| Effect | Functional placement |
|---|---|
| Squash toggle | Light/Dark appearance selector; the thumb stretches and settles |
| Hold to confirm | New chat clears a conversation after an 800 ms hold; early release drains, and click/keyboard offers explicit confirmation |
| Magnetic button | Ask Synaptix and article Ask AI CTAs, pointer-only bounded translation |
| Tab pill glide | Category filter, leading and trailing edges have staggered motion |
| Skeleton handoff | First feed load and database search, actual content appears as soon as received |
| Button to progress | Real news refresh and chat request; indeterminate until actual completion, stop remains accessible |
| Origin-aware menu | Appearance popover grows from its trigger, closes on Escape or outside pointer |
| Search expand | Compact field unrolls on focus and remains open for queries |
| Velocity value bubble | Local read-aloud speed (0.75–1.5×), next speech phrase uses chosen rate |
| Liquid heart | Saved story controls; fill and ripple reflect real bookmark state |

Theme preference is independent of malformed bookmarks, applied from the initial
document head, and reacts to system changes and cross-tab preference updates.
Explicit light/dark choices override the OS; the existing local storage key is
preserved. If storage is unavailable, the current page can still change its
appearance. Reduced-motion mode disables motion but retains functional controls.
The actual iPhone Safari/device read-aloud behavior remains a separate QA task.
CI uses synthetic news and mocked chatbot replies; no real user content or paid
AI calls are needed for these GUI tests.

For the next joint review, Robin and Saumya should test all ten interactions
in system, light and dark modes on both Mac and iPhone, including keyboard
navigation, long press, and reading speed. Confirm that animations enhance
clarity rather than slowing the workflow.

### Cinematic news wire and signal field

Following Robin's reference, the initial large filmstrip was replaced with
a compact fixed news wire along the bottom of Home (All topics), and an
original animated dot-mesh signal field behind the introduction. On mobile,
the ticker sits just above the bottom navigation with reserved page space.
It reuses up to ten unique, newest indexed articles from the existing feed
and opens the actual article reader. There are no additional requests,
animation packages, paid model calls, external assets or tracking.
The ticker loops continuously, with the repeat excluded from keyboard
navigation and screen-reader announcements. Motion pauses on hover,
keyboard focus, hidden tabs, manual touch/trackpad scrolling and explicit
Pause. The pause control also stops the ambient background. Both palettes
use the existing theme tokens and reduced-motion mode remains fully usable.
The source-refresh indicator reflects the actual worker state, not fake
live coverage.

The synthetic browser smoke suite now checks fixed ticker placement on
desktop and mobile, native scroll movement, seamless wrap, explicit pause
and resume, hover pause, reduced-motion behavior, decorative background
and opening an article. Physical iPhone Safari review remains necessary
before public launch.

### Interactive editorial dashboard

Robin requested a more visibly alive application rather than a static dashboard.
The Home introduction now includes a theme-aware, original signal constellation:
the actual loaded-story count sits at the center, with up to four clickable top
topics and their real counts. Selecting a node opens Explore with that topic
selected. The decorative scanning ring follows the ticker's motion state and
OS reduced-motion preference. The introduction retains the AI CTA.

The featured briefing has manual previous/next navigation across up to five
real stories (selected according to the current sort order). Manual navigation
does not interrupt reading with unexpected auto-advances; changing the sort or
navigation resets the selection. News cards have pointer-following highlight
and gentle lift, disabled for reduced motion. The existing top-topic and company
panels now have animated bars scaled relative to the most-covered item in that
panel. All count labels remain actual values from the loaded feed. No new
dependencies, provider calls, telemetry, database writes or extra feed requests
were added. Browser tests cover the map's real navigation, featured cycling,
pointer highlight and coverage bars, as well as previous accessibility and theme
checks. Physical device review remains pending.

### Motion artwork and editorial feed

After viewing Robin's screen recording, added original generative visual
artwork for the headline previews and a drifting particle field behind the
hero. The artwork is a decorative canvas pattern, not a photograph, chart,
or factual depiction of the story. It varies by article ID and topic
(circuit paths, wave streams, orbits, or particle fields). Home now uses a
single-column editorial list with small motion previews and retains the
featured carousel, signal atlas and right-hand coverage rail. Other views
keep their existing card layout with still artwork. The shared ticker
pause/play control also stops or resumes the canvas animations. Only
visible canvases redraw, at 20fps, with limited rendering resolution.
Hidden tabs and OS reduced-motion preferences stop redraws; all graphics
stay usable as stills. No browser tracking, external assets, additional
feed requests, paid AI calls or dependencies are introduced.

The previous verification caught a test attempting to see the desktop-only
coverage bar on mobile; corrected that assertion while retaining the
phone's real topic-map checks. Added fixture tests for changing canvas
frames, shared pause, off-screen idling and reduced motion. Build/browser
verification of this new design and physical iPhone testing remain pending.

### Targeted visual polish (layout retained)

Robin stopped the proposed complete redesign and asked to keep the current
GUI. No redesign was applied. The existing sidebar, header, Home layout,
reader, company and research views, navigation, typography, and features
remain unchanged. The existing small signal-art previews now layer their
animated artwork over one locally bundled original six-topic illustrative
photo atlas (WebP, approximately 227 KiB). Each image is labeled
"Illustration"; it is AI-generated representative artwork, never asserted
to be an actual photograph of the reported event. Unmatched topics use a
generic computer illustration. The atlas is served locally, with no external
image requests, tracking, paid application calls, or database changes.
The existing canvas presence/visibility state controls slow photographic
motion; the shared pause and reduced-motion preferences still work.
The original hero particle field is slightly more visible. The feed
refresh dot shows the actual worker state, only pulsing during real refresh.
Browser tests now check the local artwork loads, is labeled, and its
off-screen/pause behavior; prior visual and functional tests are retained.

### Elegant visual refinement — Monolith inspiration

Robin supplied Monolith as a visual reference but asked not to replace the
existing Synaptix GUI. Retained all screen structure, typography, feed
navigation and behavior. The Home signal field has a softer pearl/lavender
and teal palette, layered lighting, and an original tactile circular signal
lens. Moving the pointer over the hero subtly shifts its lighting (desktop
only). The center lens now opens Explore with all indexed stories, while
the topic nodes still open filtered Explore views. Its numbers come from
actual indexed feed data; it is not a decorative or simulated metric. Dark
and light use distinct theme-aware colors. No new packages, images, API calls,
storage or database changes were added. Existing motion pause, accessibility
and reduced-motion behavior are retained. Browser smoke checks cover the hub,
its actual navigation, and pointer lighting reset. The reference's interactive
scene did not initialize in the review browser; this change uses the general
interactive centerpiece idea, not its geometry or assets. Physical-device
visual review remains pending.

### Geometric article patterns (no photo thumbnails)

Robin preferred abstract patterns to photo illustrations. Removed the photo
atlas from the UI and replaced it with theme-aware CSS dot fields and seeded
canvas geometry: woven lattices for programming, contour waves for AI,
circuit traces for hardware/security, orbital lines for space, and particles
for other stories. The decorative panels require no images, remote requests,
or generation costs. Existing card layout, shared animation pause, visibility
gating, reduced motion and all backend features remain unchanged. Smoke tests
cover category variation, gradient-only surfaces, offscreen idling, and pause.
