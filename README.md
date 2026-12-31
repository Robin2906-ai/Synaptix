# Synaptix

Technology intelligence for curious readers, students and professionals. Robin Bavarva and Saumya Shah are building a news briefing and AI research workspace combining curated technology sources, beginner explanations, source previews, local semantic search and scenario analysis.

## Architecture

Next.js and TypeScript frontend · Python/FastAPI · PostgreSQL + pgvector · local MiniLM 384-dimensional embeddings · experimental hybrid retrieval and local cross-encoder reranking · direct OpenAI API (`OPENAI_MODEL=gpt-6-luna`) · optional Tavily web research.

See [Architecture](ARCHITECTURE.md), [Benchmark](BENCHMARK.md) and [Roadmap](ROADMAP.md).

## Start the existing Mac development setup

The canonical backend is `technews-frontend/backend`; keep the existing virtual environment, keys and database in place.

Terminal 1:

```bash
cd ~/technews-project/technews-frontend/backend
../../venv/bin/uvicorn api:app --host 127.0.0.1 --port 8000 --reload --no-access-log
```

Terminal 2:

```bash
cd ~/technews-project/technews-frontend
npm ci
npm run dev
```

Open http://localhost:3000. The backend defaults to the existing `technews` PostgreSQL database unless `DATABASE_URL` is configured. Direct OpenAI and Tavily secrets belong in the private project-root `.env`, never the frontend.

## Try the standalone sample edition

See the [sample review guide](docs/SAMPLE_EDITION.md) for a walkthrough, expected results and troubleshooting.

After installing dependencies, run `npm run dev:sample` on macOS or Linux and open [the local briefing](http://127.0.0.1:3000). This runs the same GUI with 18 illustrative stories. No database or API keys are needed. Search for “passkeys”, open the story and try **Ask AI**. The sample matches text locally and cites the matching story. Its saved stories are separate from live bookmarks.

Stop the sample with Control+C. The regular `npm run dev` command and production builds use FastAPI. A failed live request never switches to sample content. Run `npm test` with Node.js 24 to check sample search, citations, mocked live requests and appearance settings.

## Automatic news refresh on the existing Mac setup

For a single supervised terminal, run `bash scripts/run_local.sh` from the repository root. Add `--news` only after preparing the operational database tables, or `--news --plan` to preview without starting anything. The worker's daily allowance is bounded; Ctrl+C stops all launched services. The launcher binds to localhost and never migrates databases or installs dependencies.

The indexed feed polls every 60 seconds; RSS collection is a separate, explicitly enabled worker. First run `../../venv/bin/python refresh_news.py --check` from `backend/` (read-only; no paid calls). Add `--probe-feeds` for a no-LLM RSS diagnostic. Follow the [local refresh troubleshooting and safe activation instructions](docs/RELEASE_OPERATIONS.md#troubleshoot-the-existing-mac-installation) to back up the actual target database, prepare the required tables, and enable a bounded news schedule.

### Where the news comes from

`sources` in `backend/news_collector.py` lists 57 feeds:

- **News:** TechCrunch, Ars Technica, Engadget, MIT Technology Review, Tom's Hardware, ServeTheHome, The Robot Report, IEEE Spectrum, Semiconductor Engineering, Krebs on Security, Quanta Magazine, MacRumors, New Atlas, InfoQ, The Hacker News, SecurityWeek, EFF, Space.com, CleanTechnica, TechRadar, AppleInsider, SlashGear, TechSpot, Hackaday, Tech.eu, The Next Web, Universe Today, MarkTechPost, Help Net Security, Droid Life, Hacker News
- **Research and science:** MIT News, Google DeepMind, Google Research, Microsoft Research, Hugging Face, NASA
- **Companies:** OpenAI, Google AI, Microsoft, Meta Engineering, AWS Machine Learning, Cloudflare, NVIDIA, Apple, Stack Overflow, GitHub Blog, Google, Google Cloud, Android Developers, Apple Developer, Apple Machine Learning, WebKit, Windows, Microsoft Security, Meta, PlayStation

Google News is not a source: its `robots.txt` does not allow automated readers.

Publishers with the fewest stories in the last 14 days are read first, one story from each in turn, so a small budget widens the mix.

For each new story the collector:

1. Reads the whole article from the publisher's page, if its `robots.txt` allows that, or from its feed. `FEED_ONLY` publishers are read from the feed alone.
2. Skips stories without enough text, promotions, and copies of a stored story (same address, near-identical title or mostly the same text). Coverage of one event by two newsrooms is kept.
3. Sends up to 4,500 characters to the analyzer: the opening and the paragraphs that say most about the story, chosen on this computer (`news_input.py`). It skips stories that aren't about technology or rate 1–2 for importance.
4. Saves the briefing with the full article text in `article_texts`. The public API never returns that text.

An existing database needs `db_setup.py --apply` once to add the table. After that, `backfill_article_text.py` counts older stories without text and `--apply` fetches them. Neither makes AI calls.

### How Ask AI finds an answer

1. `article_passages.py` splits each stored article into passages of up to 200 tokens, on paragraph and sentence boundaries. No text is left out, and neighbours overlap slightly. The news worker indexes new articles. Run `article_passages.py --apply` once after a backfill.
2. A question is matched against every passage by meaning and by its words, with rare words counting more. The two rankings are combined. Unrelated passages are dropped.
3. A small ranking model on this computer (`local_reranker.py`, no AI calls) reads the question next to the 15 best passages. One to four go to the AI: when one clearly answers, much weaker ones are left out. If none clearly answers, it looks again inside the likely stories and sends up to eight.
4. With a story open, only that story's best passages are sent. A short story is sent whole, a summary question gets the briefing and the opening, and a question such as "list every company" gets up to 10,000 characters.
5. The web is searched once, and only when the stored stories don't clearly answer, are older than two weeks for a question about recent news, or the question compares things or asks what if. At most four pages are used, 800 characters each.
6. Earlier messages are sent only with a follow-up question, and then only the last turn.
7. On your own computer (`SYNAPTIX_DEPLOYMENT_MODE=local`, the default), the same question over the same evidence within an hour is answered from memory without the AI. Answers are not written to disk, and shared servers don't keep them.

8. Some questions need no AI at all (`ready_answers.py`). "Explain this simply", "Why does it matter?" and "Summarize this" on an open story are answered from its stored briefing, and "What is the latest news about Samsung?" from the newest stored stories. Asking again goes to the AI.

The API prints how many tokens each answer used, never the question. The choices are in `answer_context.py`.

Stories without stored text are still found by their briefings. The experimental engine (`SYNAPTIX_EXPERIMENTAL_RESEARCH=1`) doesn't use passages. Measurements are in [BENCHMARK.md](BENCHMARK.md).

### Reading aloud

On your own computer, Listen uses a natural voice (`natural_voice.py`, the open Kokoro-82M model) that runs without any AI provider or cost. The first use downloads about 330 MB. Until it is ready, or when its packages are missing, the browser's own voice reads. A shared server leaves it off unless `SYNAPTIX_NATURAL_VOICE=1`, because each listener uses its processor. The model is Apache 2.0; the pronunciation packages `phonemizer` and `espeak-ng` are GPL v3, so check that licence before giving out the software itself.

## Reading the Daily Briefing

- Hover over the news wire to slow it down. Move away to restore speed. A keyboard focus inside the wire stops it for reading, and a touch or trackpad scroll gives manual control temporarily. Disable **Animate headlines** in Appearance for a stationary wire. The operating system's reduced-motion preference takes priority.
- The front page opens with important recent stories rather than the newest one (`lib/frontPage.ts`). A story loses one point of its 1–10 importance for every 12 hours behind the newest story, a briefing written from a headline alone loses half a point, and no topic takes more than two of the six places and no publisher more than one, while others from the last week are available. The list below is close to newest first, with one publisher's stories spread out (`mixPublishers`).
- Nearby stories without a publisher photograph get different illustrations (`lib/storyPrints.ts`).
- On a story, drag the **A–A** slider next to the reading level to set the text size, from 80% to 160%. It is also in Synaptix AI and applies to both. The choice stays on this device.
- Print a story, or save it as a PDF, from the browser's own print command. Buttons and menus are left out and the text is always dark on white.
- **Back to top** appears after scrolling well down a page.
- Press `/` to focus search. Escape clears a query or leaves an empty search. Use the topic controls to browse more categories.
- The top four stories open the page as posters. Each illustration has its own background colour, and neighbouring stories get different ones. The paper on the first poster shifts slightly with the pointer and with scrolling. Our illustrations are decoration and are never presented as news photographs.
- **60-second edition** shows up to six top stories one at a time and then ends. Swipe, use the arrow keys, or let it run. It does not run by itself when motion is off.
- Opening a story grows its picture into the story page in browsers that support view transitions. **Make a poster** draws a 1080 × 1350 picture of the story in the browser, from our own artwork, with the publisher named.
- Ask AI can show the sentence behind an answer. It is copied word for word from the stored article (`backend/answer_proof.py`), and is left out when no sentence clearly matches.
- Inspect the desktop publication chart by hovering over an hour or using the arrow keys. It covers the last 24 hours within the loaded articles only. Open the check time to inspect source freshness and worker status. The wire uses the ten newest distinct indexed stories in the loaded feed.
- The display font is served locally. The [Geist license](public/fonts/Geist-LICENSE.txt) accompanies the Latin variable font file.

## Story pages and search engines

Explore, Companies, Saved and Ask AI have addresses too, such as `/?view=explore&topic=Robotics`, so reload, Back and shared links work. Search text is never placed in an address. Going back from a story returns to the same place in the list. `components/SynaptixApp.tsx` answers Back and Forward between these pages itself through `lib/backForward.ts`, whose listener must load before the Next.js router starts, and leaves other pages to Next.js.

Each story has its own address, `/story/<id>`, rendered on the server with its title and description. **Share** copies the link. `/sitemap.xml` lists recent stories only when `SYNAPTIX_SITE_URL` is an `https://` address, which the public Compose overlay sets. Otherwise `/robots.txt` asks search engines to stay away.

## How answers choose evidence

Greetings, thanks and “what can you do” get a ready reply in the browser (`lib/smallTalk.ts`), with no search or AI call.

The assistant drops stories that are not related to the question. When the question asks for news, recent stories rank higher, stories from the last 30 days filed under the topic or company named are included, and every story is passed to the model with its publication date. The relevance cutoff was checked on a small mixed corpus (see `backend/rag_engine.py`), not yet on the real one; set `SYNAPTIX_MAX_ARTICLE_DISTANCE` to change it. Briefings written from a headline alone are labeled. Older stories that did not record their input are not.

## Real article preview images

Synaptix displays publisher-supplied image metadata from RSS or approved publisher pages. If a photo is missing or fails to load, the feed uses an abstract decorative pattern drawn locally. The reader and citation panel omit the missing photo. Image requests go directly from the reader's browser to the allowlisted publisher/CDN using no-referrer, not via a server image proxy. For any public launch, confirm the applicable publisher image-use permissions and privacy disclosures.

To populate image metadata for existing local articles without invoking a paid AI API, from the frontend repo run:

```bash
cd backend
../../venv/bin/python backfill_article_images.py --apply --limit 60
```

This explicit command adds a nullable `image_url` column if missing, then inspects existing stored RSS descriptions and known publisher HTML metadata. It updates only missing images, does not delete or reprocess stories, and does not download the image itself. The API also supports the previous schema and can display trusted images already present in RSS descriptions. Subsequent collection stores RSS metadata and reads at most 40 new publisher pages per collection run. Unsupported sources retain their original article text and have no publisher photo.

## Private beta and fresh installation

Read the [private-beta setup and release checklist](docs/BETA_LAUNCH.md) before starting a new database or using Docker. The beta configuration binds only to localhost; it is not a public production deployment.

## Tests

```bash
cd backend
../../venv/bin/python -m unittest discover -s . -v
../../venv/bin/python -m compileall -q .
cd ..
node scripts/test_chat_client.mjs
npm run build
npm run lint
```

Mocked automated tests do not require paid API calls. See [December 24 development handover](docs/DEVELOPMENT_HANDOVER_2026-12-24.md) for experiments, limitations and previous progress.

## Privacy and research

The server does not store chat messages or search queries. On your own computer the API keeps recent answers in memory for up to an hour, under a scrambled key, and loses them when it stops. The browser keeps up to 100 chats, one for each story and each new chat, and every exchange for 24 hours, plus bookmark IDs, the theme, the reading level, the text size and the headline animation setting. New chat keeps the earlier ones in the list, and each can be deleted. The gateway holds visitor IP addresses in memory for rate limiting and does not log them. The in-app `/privacy` and `/terms` pages describe this to readers; have them reviewed before a public launch and set `SYNAPTIX_CONTACT_EMAIL`. The AI and web-search providers receive necessary request data and have their own retention policies; do not enter sensitive information. Keys and private artifacts are excluded from Git. Experimental retrieval stays opt-in until relevance and actual token/latency tests are complete.

## Release operations

The optional continuous news worker, durable chat quotas, startup model prewarming,
synthetic live-model benchmark, independent relevance calibration, HTTPS edge
candidate and recovery drill are documented in [Release operations](docs/RELEASE_OPERATIONS.md).
The default setup remains local and does not send automated paid requests. Do not
activate staging/public infrastructure without the required review and credentials.

## Limited-free public release candidate

For the founder-approved target of a public free tier on an existing server, see
[Public free launch](docs/PUBLIC_FREE_LAUNCH.md). The separate public Compose
overlay requires HTTPS, a private signing key and persistent PostgreSQL quotas.
No actual server has been deployed. Private beta remains available.
