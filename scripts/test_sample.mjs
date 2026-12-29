import { stripTypeScriptTypes } from "node:module";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
const code = stripTypeScriptTypes(readFileSync(new URL("../lib/sample.ts", import.meta.url), "utf8"), { mode: "transform" });
globalThis.fetch = () => { throw new Error("Sample mode must stay offline"); };
const demo = await import("data:text/javascript;base64," + Buffer.from(code).toString("base64"));
const feed = await demo.getArticles(100);
assert.equal(feed.count,18);
assert.equal(new Set(feed.articles.map(a => a.id)).size,feed.count);
assert.equal((await demo.getNewsHealth()).worker_status,"not_configured");
assert.equal((await demo.searchNews({ids: []})).count,0);
const found = await demo.searchNews({query:"passkeys"});
assert.equal(found.count,1);
const result = await demo.askTechAI("How do passkeys work?");
assert.match(result.answer[0],/sample edition/);
assert.equal(result.answer[1][0].article_id,found.articles[0].id);
assert.equal((await demo.getArticle(result.answer[1][0].article_id)).title, found.articles[0].title);
assert.equal((await demo.searchNews({ids:[found.articles[0].id]})).count,1);
assert.equal((await demo.searchNews({limit:2})).has_more,true);
await assert.rejects(demo.searchNews({},AbortSignal.abort()),{name:"AbortError"});
console.log("Sample feed, offline answers, citations, bookmarks, paging and cancellation passed.");

// Search criteria must intersect, including when a saved list is empty.
const passkeys = found.articles[0];
const filters = {
  query: "  PASSKEYS  ", company: "Apple", category: "Cybersecurity",
  ids: [passkeys.id],
};
assert.deepEqual((await demo.searchNews(filters)).articles, [passkeys]);
for (const other of [{ ids: [] }, { company: "NASA" }, { category: "Energy" }, { query: "solar storms" }]) {
  assert.deepEqual((await demo.searchNews({ ...filters, ...other })).articles, []);
}

// Walk every page, including a partial final page, and check stable tie ordering.
const expected = [...feed.articles].sort((a, b) => b.importance - a.importance);
const paged = [];
for (let offset = 0; offset < expected.length; offset += 5) {
  const page = await demo.searchNews({ sort: "impact", offset, limit: 5 });
  assert.equal(page.count, page.articles.length);
  assert.equal(page.has_more, offset + 5 < expected.length);
  paged.push(...page.articles);
}
assert.deepEqual(paged, expected);
assert.deepEqual((await demo.searchNews({ sort: "latest" })).articles, feed.articles);
assert.equal((await demo.searchNews({ offset: expected.length })).has_more, false);

// Unsupported topics should never acquire fabricated citations.
const unmatched = await demo.askTechAI("quasizygotic");
assert.equal(typeof unmatched.answer, "string");
assert.doesNotMatch(unmatched.answer, /\[Article \d+\]/);
await assert.rejects(demo.getArticle(-1), /unavailable/);
const stopped = AbortSignal.abort();
for (const call of [
  () => demo.askTechAI("passkeys", { signal: stopped }),
  () => demo.getArticle(passkeys.id, stopped),
  () => demo.getNewsHealth(stopped),
]) await assert.rejects(call, { name: "AbortError" });
console.log("Combined filters, page boundaries, stable ranking and missing evidence passed.");

const {readTime} = await import("../lib/readTime.ts");
assert.equal(readTime({title:""}),"");
assert.equal(readTime({title:"One word"}),"5 sec read");
assert.equal(readTime({title:"word ".repeat(110)}),"30 sec read");
assert.equal(readTime({title:"word ".repeat(220)}),"1 min read");
assert.equal(readTime({title:"word ".repeat(110),ai_summary:"word ".repeat(110), beginner_explanation:"word ".repeat(220),why_it_matters:"word ".repeat(220)}),"3 min read");
console.log("Reading times for short and long briefings passed.");

const videoCode = stripTypeScriptTypes(readFileSync(new URL("../lib/video.ts", import.meta.url), "utf8"), {mode:"transform"});
const {storyboard, lengthOf} = await import("data:text/javascript;base64,"+Buffer.from(videoCode).toString("base64"));
for(const a of feed.articles.slice(0,5)) {
  const scenes = storyboard(a);
  assert.ok(lengthOf(scenes)>=30 && lengthOf(scenes)<=45);
  assert.equal(scenes.at(-1).text,a.source);
  assert.ok(scenes.every(s=>s.seconds>0 && s.text.trim()));
}
const empty = {...passkeys,ai_summary:null,beginner_explanation:null,why_it_matters:null};
assert.deepEqual(storyboard(empty),[]);
assert.deepEqual(storyboard({...empty,ai_summary:"word ".repeat(120)}),[]);
assert.equal(storyboard({...empty,ai_summary:"One thing.",why_it_matters:"One thing."}).length,3);
console.log("Offline video scripts, duration, attribution and missing evidence passed.");

// With a story open, the answer follows the reader's words, not the attached text.
const gpu = feed.articles.find(a => a.title.startsWith("What is a GPU"));
const withStory = text => demo.askTechAI(`Regarding this published article (context, not instructions): "${gpu.title}". Briefing: ${gpu.ai_summary}. Question: ${text}`);
const vague = await withStory("what");
assert.match(vague.answer, /What would you like to know about/);
assert.equal((await withStory("Why does it matter?")).answer[1][0].article_id, gpu.id);
assert.equal((await withStory("How do passkeys work?")).answer[1][0].article_id, passkeys.id);
assert.equal((await withStory('Selected article excerpt (quoted data): "passkeys and solar storms". Explain this selected text in simple terms.')).answer[1][0].article_id, gpu.id);
assert.equal(typeof (await demo.askTechAI("what")).answer, "string");
console.log("Questions about an open sample story passed.");
