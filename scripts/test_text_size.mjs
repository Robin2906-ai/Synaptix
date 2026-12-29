import { stripTypeScriptTypes } from "node:module";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const source = readFileSync(new URL("../lib/textSize.ts", import.meta.url), "utf8")
  .replace(/^import .*react.*$/m, "const useSyncExternalStore = () => {};");
const load = tag => import("data:text/javascript;base64," +
  Buffer.from(stripTypeScriptTypes(source, { mode: "transform" }) + "\n// " + tag).toString("base64"));

const prefs = new Map([["synaptix-text-size", "large"]]);
globalThis.window = new EventTarget();
window.localStorage = { getItem: key => prefs.get(key) ?? null, setItem: (key, value) => prefs.set(key, value) };

const first = await load("saved");
assert.equal(first.normalizeSize("huge"), "normal");
assert.equal(first.sizeSnapshot(), "large", "restores the saved size");
let calls = 0;
const stop = first.subscribeSize(() => calls++);
first.setTextSize("normal");
assert.equal(prefs.get("synaptix-text-size"), "normal");
assert.deepEqual([first.sizeSnapshot(), calls], ["normal", 1]);

// Another tab changes the size; unrelated keys are ignored.
const change = (key, newValue) => window.dispatchEvent(Object.assign(new Event("storage"), { key, newValue }));
change("synaptix-theme", "dark");
change("synaptix-text-size", "large");
assert.deepEqual([first.sizeSnapshot(), calls], ["large", 2]);
stop();
first.setTextSize("normal");
assert.equal(calls, 2);

// With storage blocked, the choice still works for the visit.
window.localStorage = { getItem() { throw new Error("blocked"); }, setItem() { throw new Error("blocked"); } };
const blocked = await load("blocked");
assert.equal(blocked.sizeSnapshot(), "normal");
blocked.setTextSize("large");
assert.equal(blocked.sizeSnapshot(), "large");
console.log("Text size checks passed.");
