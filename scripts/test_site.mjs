import assert from "node:assert/strict";
import { siteOrigin, storyIdFrom, storyPath } from "../lib/site.ts";

assert.equal(storyIdFrom(storyPath(42)), 42);
for (const path of ["/", "/story/", "/story/0", "/story/abc", "/story/1/x", "/story/-1", "/story/12345678901"]) {
  assert.equal(storyIdFrom(path), null, path);
}
assert.equal(siteOrigin("https://news.example.invalid/path"), "https://news.example.invalid");
for (const value of ["", "http://news.example.invalid", "https://", "not a url", "https://user:pass@example.invalid"]) {
  assert.equal(siteOrigin(value), null, value);
}
console.log("Story addresses and public origin rules passed.");
