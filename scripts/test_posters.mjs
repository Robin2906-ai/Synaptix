import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { stripTypeScriptTypes } from "node:module";

const load = async (name, replace = []) => {
  let code = stripTypeScriptTypes(readFileSync(new URL(`../lib/${name}.ts`, import.meta.url), "utf8"), { mode: "strip" });
  for (const [from, to] of replace) code = code.replace(from, to);
  const url = "data:text/javascript;base64," + Buffer.from(code).toString("base64");
  return { url, ...await import(url) };
};
const prints = await load("storyPrints");
const posters = await load("posters", [["./storyPrints", prints.url]]);
const image = await load("posterImage", [["./posters", posters.url]]);

// Every picture has its file, and its words can be read: at least 4.5 to 1.
const light = hex => {
  const full = hex.length === 4 ? [...hex.slice(1)].map(c => c + c).join("") : hex.slice(1);
  const [r, g, b] = [0, 2, 4].map(i => parseInt(full.slice(i, i + 2), 16) / 255).map(c => c <= .03928 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4);
  return .2126 * r + .7152 * g + .0722 * b;
};
assert.equal(posters.TONES.length, 12);
posters.TONES.forEach(({ ground, ink }, print) => {
  for (const small of [false, true])
    assert.ok(existsSync(new URL(`../public${posters.posterArt(print, small)}`, import.meta.url)), `picture ${print}`);
  const [a, b] = [light(ground), light(ink)].sort((x, y) => y - x);
  assert.ok((a + .05) / (b + .05) >= 4.5, `colour ${print}`);
});

// Paper tears the same way on the server and in the browser, and stays within its depth.
assert.equal(posters.tornPath(7, true), posters.tornPath(7, true));
assert.notEqual(posters.tornPath(7), posters.tornPath(8));
for (const seed of [0, 1, -5, 2147483647, 1e12])
  assert.ok(posters.tornEdge(seed).every(y => y >= 0 && y <= 1), String(seed));

// Longer headlines never get larger type.
const sizes = [10, 38, 39, 62, 63, 92, 93, 250].map(n => posters.headlineSize("x".repeat(n)));
assert.deepEqual(sizes, ["xl", "xl", "l", "l", "m", "m", "s", "s"]);

// Neighbours change colour when a topic has a choice of picture.
const chosen = prints.assignPrints([
  { id: 1, title: "Batteries", category: "Energy" },
  { id: 2, title: "When your editor runs its own tests", category: "Programming" },
]);
assert.deepEqual([...chosen.values()], [6, 11]);

// The shared picture keeps every word, in order.
const title = "Why a remarkably long technology headline still has to fit on one poster";
const lines = image.wrap(title, 20, text => text.length);
assert.equal(lines.join(" "), title);
assert.ok(lines.every(line => line.length <= 20));
assert.deepEqual(image.wrap("Antidisestablishmentarianism now", 10, t => t.length), ["Antidisestablishmentarianism", "now"]);
// Sources written as a group open one by one.
const { singleCitations } = await load("citations");
assert.equal(singleCitations("Limited [Articles 1, 12]. So [Article 3 and Article 6]."), "Limited [Article 1] [Article 12]. So [Article 3] [Article 6].");
for (const same of ["Known [Article 4].", "The [Articles of 1776] stay.", "a [1, 2] list"]) assert.equal(singleCitations(same), same);
console.log("Poster colours, torn edges, headline sizes, neighbours, line breaks and grouped sources passed.");

const { spreads, standfirst } = await import("data:text/javascript;base64," +
  Buffer.from(stripTypeScriptTypes(readFileSync(new URL("../lib/spreads.ts", import.meta.url), "utf8"))).toString("base64"));
for (let count = 0; count < 40; count++) {
  const stories = Array.from({ length: count }, (_, n) => n);
  const page = spreads(stories);
  // Every story once and in order, and no row with a hole.
  assert.deepEqual(page.flatMap(({ lead, sides, briefs }) => [...(lead === undefined ? [] : [lead]), ...sides, ...briefs]), stories);
  assert(page.every(({ lead, sides, briefs }) => sides.length === (lead === undefined ? 0 : 2) && briefs.length <= 4 && (lead === undefined || briefs.length !== 1)));
}
assert.equal(standfirst("The U.S. Senate passed the bill on Tuesday night. More follows."), "The U.S. Senate passed the bill on Tuesday night.");
assert.equal(standfirst("The first sentence says what happened. The second adds a price. A third is too long to fit.", 70), "The first sentence says what happened. The second adds a price.");
assert.equal(standfirst(""), "");
console.log("Newspaper rows and standfirsts passed.");
