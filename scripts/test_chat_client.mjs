// Run with Node 24+; no npm packages, network requests or paid calls.
import { stripTypeScriptTypes } from "node:module";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const code = stripTypeScriptTypes(readFileSync(new URL("../lib/api.ts", import.meta.url), "utf8"), { mode: "transform" });
const { askTechAI, searchNews } = await import("data:text/javascript;base64," + Buffer.from(code).toString("base64"));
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
