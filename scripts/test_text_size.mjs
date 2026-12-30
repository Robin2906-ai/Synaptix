import { stripTypeScriptTypes } from "node:module";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const source = readFileSync(new URL("../lib/textSize.ts", import.meta.url), "utf8")
  .replace(/^import .*react.*$/m, "const useSyncExternalStore = () => {};");
const load = tag => import("data:text/javascript;base64," +
  Buffer.from(stripTypeScriptTypes(source, { mode: "strip" }) + "\n// " + tag).toString("base64"));

const prefs = new Map([["synaptix-text-size", "large"]]);
globalThis.window = new EventTarget();
window.localStorage = { getItem: key => prefs.get(key) ?? null, setItem: (key, value) => prefs.set(key, value) };

const first = await load("saved");
for (const [value, size] of [["huge", 100], [null, 100], ["", 100], ["NaN", 100], ["constructor", 100], ["112", 110], [5, 80], ["9999", 160], ["small", 85]])
  assert.equal(first.normalizeSize(value), size, String(value));
assert.equal(first.sizeSnapshot(), 125, "restores the choice made with the earlier buttons");
let calls = 0;
const stop = first.subscribeSize(() => calls++);
first.setTextSize(90);
assert.equal(prefs.get("synaptix-text-size"), "90");
assert.deepEqual([first.sizeSnapshot(), calls], [90, 1]);

// Another tab changes the size; unrelated keys are ignored.
const change = (key, newValue) => window.dispatchEvent(Object.assign(new Event("storage"), { key, newValue }));
change("synaptix-theme", "dark");
change("synaptix-text-size", "140");
assert.deepEqual([first.sizeSnapshot(), calls], [140, 2]);
stop();
first.setTextSize(90);
assert.equal(calls, 2);

// With storage blocked, the choice still works for the visit.
window.localStorage = { getItem() { throw new Error("blocked"); }, setItem() { throw new Error("blocked"); } };
const blocked = await load("blocked");
assert.equal(blocked.sizeSnapshot(), 100);
blocked.setTextSize(130);
assert.equal(blocked.sizeSnapshot(), 130);
console.log("Text size checks passed.");
