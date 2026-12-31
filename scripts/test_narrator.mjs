import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { stripTypeScriptTypes } from "node:module";

const source = readFileSync(new URL("../lib/narrator.ts", import.meta.url), "utf8")
  .replace('import { API_URL } from "./api";', 'const API_URL = "http://api.test";');
const { speechParts, spokenWord, naturalVoice, playNatural } = await import("data:text/javascript;base64," +
  Buffer.from(stripTypeScriptTypes(source)).toString("base64"));

const story = "Apple shipped a chip. It costs $5.5 billion to make. Dr. Lee said \"yes.\" More follows.\n\nWhy it matters: " + "many words ".repeat(60);
const parts = speechParts(story);
assert.equal(parts[0].text, "Apple shipped a chip.");
assert(parts[1].text.startsWith("It costs $5.5 billion to make."));
assert.equal(parts[1].paragraph, true);
assert(parts.every(part => part.text.length <= 281));
const words = value => value.replace(/\s+/g, " ").trim();
assert.equal(words(parts.map(part => part.text).join(" ")), words(story));
assert.deepEqual(speechParts(" \n "), []);
assert.equal(speechParts("x".repeat(700)).map(part => part.text).join(""), "x".repeat(700));

const line = "One two, three.";
assert.equal(line.slice(...Object.values(spokenWord(line, 0)).slice(0, 2)), "One");
const last = spokenWord(line, 1);
assert.equal(line.slice(last.start, last.end), "three.");

// Playback: in order, the next part prepared early, and the device voice gets what is left after a failure.
const played = [], asked = [];
globalThis.requestAnimationFrame = () => 0;
globalThis.cancelAnimationFrame = () => {};
globalThis.Audio = class {
  duration = 1; currentTime = 0;
  constructor(src) { this.src = src; }
  async play() { if (!this.src.startsWith("data:")) { played.push(this.src); setTimeout(() => this.onended?.(), 1); } }
  pause() {}
};
URL.createObjectURL = blob => blob;
URL.revokeObjectURL = () => {};
let broken = "";
globalThis.fetch = async (url, options) => {
  if (!options.body) return { ok: true, json: async () => ({ available: true }) };
  const { text } = JSON.parse(options.body);
  asked.push(text);
  return { ok: text !== broken, blob: async () => text };
};
assert.equal(await naturalVoice(), true);
const three = ["a", "b", "c"].map(text => ({ text, paragraph: false }));
await new Promise(resolve => playNatural(three, { rate: () => 1, onEnd: resolve, onFail: assert.fail }));
assert.deepEqual([played, asked], [["a", "b", "c"], ["a", "b", "c"]]);
played.length = 0;
broken = "b";
assert.equal(await new Promise(resolve => playNatural(three, { rate: () => 1, onEnd: assert.fail, onFail: resolve })), 1);
assert.deepEqual(played, ["a"]);
played.length = 0;
broken = "";
playNatural(three, { rate: () => 1, onEnd: assert.fail, onFail: assert.fail }).stop();
await new Promise(resolve => setTimeout(resolve, 20));
assert.deepEqual(played, []);
console.log("Narration parts, spoken word, order, fallback and stopping passed.");
