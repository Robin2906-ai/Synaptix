// Run with Node 24+; no npm packages, network requests or paid calls.
import { stripTypeScriptTypes } from "node:module";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const code = stripTypeScriptTypes(readFileSync(new URL("../lib/api.ts", import.meta.url), "utf8"), { mode: "transform" });
const { askTechAI, searchNews, publisherHeadlines } = await import("data:text/javascript;base64," + Buffer.from(code).toString("base64"));
process.env.NEXT_PUBLIC_SYNAPTIX_STREAM = "1";
const payload = new TextEncoder().encode([
  { type: "status", stage: "generating" }, { type: "delta", text: "Hé" }, { type: "delta", text: "llo" },
  { type: "done", answer: "Héllo", sources: [] },
].map((e) => JSON.stringify(e)).join("\n") + "\n");
globalThis.fetch = async (url, options) => {
  assert.ok(url.endsWith("/chat/stream"));
  assert.equal(JSON.parse(options.body).conversation_context, "Prior turn");
  return new Response(new ReadableStream({
    start(controller) {
      for (let i = 0; i < payload.length; i += 3) controller.enqueue(payload.slice(i, i + 3));
      controller.close();
    },
  }));
};
const deltas = [], stages = [];
const result = await askTechAI("test", {
  onDelta: (part) => deltas.push(part), onStatus: (stage) => stages.push(stage),
  conversationContext: "Prior turn",
});
assert.deepEqual(result.answer, ["Héllo", []]);
assert.deepEqual(deltas, ["Hé", "Héllo"]);
assert.deepEqual(stages, ["generating"]);

globalThis.fetch = async () => new Response('{"type":"delta","text":"partial"}\n');
await assert.rejects(askTechAI("test", { onDelta() {} }), /Incomplete chat stream/);

process.env.NEXT_PUBLIC_SYNAPTIX_STREAM = "0";
globalThis.fetch = async () => new Response('{"error":"private test"}', { headers: { "content-type": "application/json" } });
await assert.rejects(askTechAI("test"), /Chat request failed/);
console.log("3 chat-client transport tests passed (mock fetch).");
globalThis.fetch = async (_, options) => {
  assert.equal(options.headers.Authorization, "Bearer beta-test");
  assert.ok(!options.body.includes("beta-test"));
  return new Response('{"detail":"private error"}', {status: 401});
};
await assert.rejects(askTechAI("test", {accessKey:"beta-test"}), e => e.status === 401 && !e.message.includes("private error"));
globalThis.fetch = async (_, options) => {
  assert.equal(options.headers.Authorization, undefined);
  return new Response('{"answer":"ok"}');
};
assert.equal((await askTechAI("test")).answer, "ok");
{
  const inner = globalThis.fetch;
  const bodies = [];
  globalThis.fetch = (url, options) => { bodies.push(JSON.parse(options.body)); return inner(url, options); };
  await askTechAI("test", {articleId: 7});
  await askTechAI("test");
  assert.equal(bodies[0].article_id, 7);
  assert.ok(!("article_id" in bodies[1]));
  globalThis.fetch = inner;
}
console.log("2 beta access transport tests passed (mock fetch).");

globalThis.fetch = async (url, options) => {
  assert.ok(url.endsWith("/articles/search"));
  assert.ok(!url.includes("private-test-term"));
  assert.equal(options.method, "POST");
  assert.equal(JSON.parse(options.body).query, "private-test-term");
  return new Response('{"count":0,"articles":[],"has_more":false}');
};
assert.equal((await searchNews({query:"private-test-term"})).has_more, false);
console.log("News search privacy transport test passed (mock fetch).");

delete process.env.NEXT_PUBLIC_SYNAPTIX_STREAM;
for (const status of [401, 403, 409, 429, 500, 503]) {
  let calls = 0;
  globalThis.fetch = async (url) => {
    assert.ok(url.endsWith("/chat/stream"));
    calls++;
    return new Response("{}", {status});
  };
  await assert.rejects(askTechAI("test", {onDelta(){}}), e => e.status === status);
  assert.equal(calls, 1);
}
const paths = [];
globalThis.fetch = async url => {
  paths.push(new URL(url, "http://localhost").pathname);
  return paths.length === 1
    ? new Response('{"detail":"Experimental streaming is disabled."}', {status:409})
    : Response.json({answer:"ok"});
};
assert.equal((await askTechAI("test", {onDelta(){}})).answer, "ok");
assert.ok(paths[0].endsWith("/chat/stream") && paths[1].endsWith("/chat"));

const { answerPacer } = await import("../lib/answerPacer.ts");
const motion = Object.assign(new EventTarget(), {matches:false});
globalThis.window = {matchMedia: () => motion};
globalThis.document = Object.assign(new EventTarget(), {hidden:false});
let frame;
globalThis.requestAnimationFrame = callback => {frame = callback; return 1;};
globalThis.cancelAnimationFrame = () => {frame = undefined;};
const updates = [];
const controller = new AbortController();
const pacer = answerPacer(text => updates.push(text), controller.signal);
const full = "A🚀" + " longer streamed answer".repeat(100);
pacer.update("A🚀");
frame(performance.now());
assert.deepEqual(updates, ["A🚀"]);
pacer.update(full);
const draining = pacer.finish(full);
const start = performance.now();
for (let t = 35; frame && t <= 525; t += 35) {
  const next = frame;
  frame = undefined;
  next(start + t);
}
assert.equal(frame, undefined);
await draining;
assert.ok(updates.length > 3 && updates.every(text => full.startsWith(text)));
assert.equal(updates.at(-1), full);
const cancelled = answerPacer(() => assert.fail("stale render"), controller.signal);
const pending = cancelled.finish(full);
controller.abort();
await assert.rejects(pending, {name:"AbortError"});
assert.equal(frame, undefined);
for (const hidden of [true,false]) {
  document.hidden = hidden;
  motion.matches = !hidden;
  const immediate = [];
  await answerPacer(text => immediate.push(text), new AbortController().signal).finish(full);
  assert.deepEqual(immediate, [full]);
}
console.log("Default streaming, safe fallback, burst pacing, abort and reduced motion passed.");

const headline = {title:"New release", source:"OpenAI", url:"https://openai.com/news/", published_at:"2026-01-03T00:00:00Z"};
globalThis.fetch = async () => Response.json({headlines:[
  null, {...headline, title:" "}, {...headline, source:"toString"},
  {...headline, url:"https://openai.com.example.invalid/"},
  {...headline, url:"https://user@openai.com/"},
  {...headline, url:"https://openai.com:8888/news/"},
  {...headline, source:"Google AI"}, headline
]});
assert.deepEqual(await publisherHeadlines(new AbortController().signal), [headline]);
console.log("Direct headline links match their declared publishers.");

const wireRequest = new AbortController();
let wireSignal;
globalThis.fetch = (_, {signal}) => new Promise((_, reject) => {
  wireSignal = signal;
  signal.addEventListener("abort", () => reject(signal.reason));
});
const inFlight = publisherHeadlines(wireRequest.signal);
wireRequest.abort();
assert.deepEqual(await inFlight, []);
assert.equal(wireSignal.aborted, true);
globalThis.fetch = async () => new Response("broken");
assert.deepEqual(await publisherHeadlines(new AbortController().signal), []);
console.log("Cancelled or malformed wire responses fall back to indexed stories.");
