import { stripTypeScriptTypes } from "node:module";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const source = readFileSync(new URL("../lib/readingLevel.ts", import.meta.url), "utf8")
  .replace(/^import .*react.*$/m, "const useSyncExternalStore = () => {};");
const load = tag => import("data:text/javascript;base64," +
  Buffer.from(stripTypeScriptTypes(source, { mode: "transform" }) + "\n// " + tag).toString("base64"));

const prefs = new Map([["synaptix-reading-level", "simple"]]);
globalThis.window = new EventTarget();
window.localStorage = { getItem: key => prefs.get(key) ?? null, setItem: (key, value) => prefs.set(key, value) };

const first = await load("saved");
assert.equal(first.normalizeLevel("expert"), "standard");
assert.equal(first.levelSnapshot(), "simple", "restores the saved level");
let calls = 0;
const stop = first.subscribeLevel(() => calls++);
first.setReadingLevel("standard");
assert.equal(prefs.get("synaptix-reading-level"), "standard");
assert.deepEqual([first.levelSnapshot(), calls], ["standard", 1]);

// Another tab changes the level; unrelated keys are ignored.
const change = (key, newValue) => window.dispatchEvent(Object.assign(new Event("storage"), { key, newValue }));
change("synaptix-theme", "dark");
change("synaptix-reading-level", "simple");
assert.deepEqual([first.levelSnapshot(), calls], ["simple", 2]);
stop();
first.setReadingLevel("standard");
assert.equal(calls, 2);

// With storage blocked, the choice still works for the visit.
window.localStorage = { getItem() { throw new Error("blocked"); }, setItem() { throw new Error("blocked"); } };
const blocked = await load("blocked");
assert.equal(blocked.levelSnapshot(), "standard");
blocked.setReadingLevel("simple");
assert.equal(blocked.levelSnapshot(), "simple");
console.log("Reading level checks passed.");
