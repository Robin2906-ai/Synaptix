// Run in a dedicated Node 24 process. No network or provider credentials needed.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { registerHooks, stripTypeScriptTypes } from "node:module";

// Resolve these extensionless Next.js imports without rewriting the code under test.
const lib = new URL("../lib/", import.meta.url);
registerHooks({
  resolve(specifier, context, next) {
    if (context.parentURL?.startsWith(lib.href) && ["./api", "./sample"].includes(specifier)) {
      return next(specifier + ".ts", context);
    }
    return next(specifier, context);
  },
  load(url, context, next) {
    if (!url.startsWith(lib.href)) return next(url, context);
    const source = stripTypeScriptTypes(readFileSync(new URL(url), "utf8"), { mode: "transform" });
    return { format: "module", source, shortCircuit: true };
  },
});

process.env.NEXT_PUBLIC_API_URL = "https://synaptix.invalid";
const paths = [];
globalThis.fetch = async url => {
  const request = new URL(url);
  assert.equal(request.origin, "https://synaptix.invalid");
  paths.push(request.pathname);
  return new Response(null, { status: 503 });
};

for (const [mode, flag, sample] of [
  ["development", "1", true],
  ["development", undefined, false],
  ["development", "0", false],
  ["production", "1", false],
  ["production", undefined, false],
]) {
  process.env.NODE_ENV = mode;
  if (flag === undefined) delete process.env.NEXT_PUBLIC_SYNAPTIX_SAMPLE;
  else process.env.NEXT_PUBLIC_SYNAPTIX_SAMPLE = flag;
  paths.length = 0;
  // A distinct URL evaluates the module-level switch afresh for each scenario.
  const edition = await import(new URL("edition.ts?" + mode + "-" + flag, lib));
  assert.equal(edition.sampleMode, sample);
  const calls = [
    () => edition.getArticles(100),
    () => edition.getArticle(11),
    () => edition.searchNews({ query: "passkeys" }),
    () => edition.getNewsHealth(),
    () => edition.askTechAI("How do passkeys work?"),
  ];
  if (sample) {
    const [feed, story, results, health, response] = await Promise.all(calls.map(call => call()));
    assert.equal(feed.articles[0].id, story.id);
    assert.equal(health.worker_status, "not_configured");
    assert.equal(response.answer[1][0].article_id, results.articles[0].id);
    assert.deepEqual(paths, []);
  } else {
    // All five operations must surface the outage instead of returning demo data.
    for (const call of calls) await assert.rejects(call);
    assert.deepEqual(paths, ["/articles", "/articles/11", "/articles/search", "/health/news", "/chat"]);
  }
}
console.log("Five edition configurations passed, including live outages and offline isolation.");
