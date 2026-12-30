import assert from "node:assert/strict";
import { limitMessage } from "../lib/chatLimit.ts";
import { leadStories, mixPublishers, newsstand } from "../lib/frontPage.ts";
import { assignPrints, suitablePrints } from "../lib/storyPrints.ts";
import { viewFrom, viewPath } from "../lib/view.ts";

const now = Date.parse("2026-12-29T15:00:00Z");
const story = (id, importance, hoursAgo, category = "Topic " + id, image_url = null) => ({
  id, importance, category, image_url, title: "Story " + id,
  published_at: hoursAgo === null ? null : new Date(now - hoursAgo * 3_600_000).toISOString(),
});
const ids = stories => leadStories(stories).map(item => item.id);

// An important story beats a newer minor one, but not for ever.
assert.equal(ids([story(1, 5, 0), story(2, 7, 3)])[0], 2);
assert.equal(ids([story(1, 5, 0), story(2, 7, 48)])[0], 1);
// Between equals, a briefing written from the story leads one written from its headline.
assert.deepEqual(ids([{ ...story(1, 6, 0), analysis_basis: "title" }, { ...story(2, 6, 1), analysis_basis: "feed" }]), [2, 1]);
// Missing dates never lead, and nothing is dropped or repeated.
assert.deepEqual(ids([story(1, 10, null), story(2, 3, 1)]), [2, 1]);
assert.deepEqual(leadStories([]), []);
// One busy topic leaves room for others, and fills the page when there are none.
const busy = [1, 2, 3, 4, 5, 6, 7].map(id => story(id, 9, id / 10, "AI"));
assert.deepEqual(ids([...busy, story(8, 4, 1, "Space"), story(9, 4, 1, "Energy")]).sort(), [1, 2, 3, 4, 8, 9]);
assert.equal(ids(busy).length, 6);
// One busy publisher takes one place while others have recent stories, but old news never leads for variety.
const from = (id, source, importance = 9, hoursAgo = id / 10) => ({ ...story(id, importance, hoursAgo), source });
const wires = [1, 2, 3, 4, 5, 6, 7, 8].map(id => from(id, "Busy"));
const others = [11, 12, 13, 14, 15].map(id => from(id, "Paper " + id, 4, 5));
assert.deepEqual(ids([...wires, ...others]), [1, 11, 12, 13, 14, 15]);
assert.deepEqual(ids([...wires, ...others.map(item => ({ ...item, published_at: story(1, 1, 24 * 30).published_at }))]), [1, 2, 3, 4, 5, 6]);

// The list keeps every story and spreads one publisher out, without reaching far back for another.
const mixed = mixPublishers([...wires, from(20, "A"), from(21, "B"), from(22, "C"), from(23, "A")]);
assert.deepEqual(mixed.map(item => item.id).sort((a, b) => a - b), [1, 2, 3, 4, 5, 6, 7, 8, 20, 21, 22, 23]);
assert.deepEqual(mixed.slice(0, 5).map(item => item.source), ["Busy", "A", "B", "C", "Busy"]);
const long = Array.from({ length: 40 }, (_, i) => from(100 + i, "Busy"));
assert.equal(mixPublishers([...long, from(1, "Late")])[1].id, 101);
assert.deepEqual(mixPublishers([]), []);

const stands = newsstand([from(1, "A", 5, 3), from(2, "B", 5, 1), from(3, "A", 5, 2)]);
assert.deepEqual(stands.map(stand => [stand.publisher, stand.headlines.map(item => item.id)]), [["B", [2]], ["A", [3, 1]]]);

// A photograph is included without displacing the lead.
const plain = [1, 2, 3, 4, 5, 6].map(id => story(id, 8, id / 10));
const pictured = ids([...plain, story(7, 6, 1, "Photo", "https://example.invalid/a.png")]);
assert.equal(pictured[0], 1);
assert.equal(pictured[5], 7);

// Neighbouring stories on the same topic get different, suitable illustrations.
const ai = Array.from({ length: 12 }, (_, i) => ({ id: i + 1, title: "Models", category: "Artificial Intelligence" }));
const prints = [...assignPrints(ai).values()];
prints.forEach((print, i) => {
  assert(suitablePrints(ai[i]).includes(print));
  assert(!prints.slice(Math.max(0, i - 3), i).includes(print), "repeated near position " + i);
});
assert.equal(assignPrints([ai[0], ai[1], ai[0]]).size, 2);

// Addresses survive a round trip, and unknown values fall back to the front page.
for (const view of [
  { page: "Home", topic: "All", company: "" }, { page: "Explore", topic: "Space Technology", company: "" },
  { page: "Explore", topic: "All", company: "AT&T / Bell?" }, { page: "AI Assistant", topic: "All", company: "" },
]) assert.deepEqual(viewFrom(new URL(viewPath(view), "https://a.invalid").search), view);
assert.equal(viewPath({ page: "Home", topic: "All", company: "" }), "/");
assert.equal(viewFrom("?view=constructor").page, "Home");
assert.equal(viewPath(viewFrom("?company=Aurora")), "/");
assert.equal(viewFrom("?view=explore&company=" + "x".repeat(999)).company.length, 200);

assert.match(limitMessage(3), /few seconds/);
assert.match(limitMessage(60), /a minute/);
assert.match(limitMessage(86400), /tomorrow/);
assert.match(limitMessage(7200), /2 hours/);
assert.match(limitMessage(null), /try again later/i);
console.log("Front page order, illustrations, page addresses and limit messages passed.");
