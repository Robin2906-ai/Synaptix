import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { stripTypeScriptTypes } from "node:module";

const source = readFileSync(new URL("../lib/chatHistory.ts", import.meta.url), "utf8");
const {DAY, CHAT_KEY, CHATS_KEY, chatTitle, deleteChat, readChats, saveChat} = await import("data:text/javascript;base64," +
  Buffer.from(stripTypeScriptTypes(source)).toString("base64"));
const db = new Map();
globalThis.localStorage = {
  setItem: (key, value) => db.set(key, value),
  getItem: key => db.get(key),
  removeItem: key => db.delete(key),
};
const now = Date.now();
const ref = {title:"Example", article_id:3, number:1, source:"Fixture", url:"https://example.org", raw:"should never persist"};
function turn(id, expires) {
  return [
    {role:"user", content:String(id), expires},
    {role:"assistant", content:"Response", expires, sources:[ref, {...ref, url:"https://account:password@example.org"}]},
  ];
}
const chat = (id, messages, extra = {}) => ({id, title:"Chat " + id, messages, ...extra});
const readChat = when => readChats(when)[0]?.messages ?? [];
assert(saveChat(chat("a", [...turn(0, now+DAY-1000), ...turn(1, now+DAY)]), now));
assert.doesNotMatch(db.get(CHATS_KEY), /password|never persist/);
assert.equal(readChat(now).length, 4);
assert.equal(readChat(now+DAY-1000)[0].content, "1");
assert.deepEqual(readChats(now+DAY), []);
assert.equal(db.size, 0);
const records = Array.from({length:53}, (_,i) => turn(i, now+DAY)).flat();
assert(saveChat(chat("a", [...records, {role:"user", content:"draft", expires:now+DAY}]), now));
assert.equal(readChat(now).length, 100);
assert.equal(readChat(now)[0].content, "3");
assert(!db.get(CHATS_KEY).includes("draft"));

// Chats stay apart, newest first, and saving or deleting one leaves the others.
db.clear();
assert(saveChat(chat("news", turn("Q1", now+DAY-5000), {article:{id:7, title:"Apple story"}}), now));
assert(saveChat(chat("other", turn("Q2", now+DAY-3000)), now));
assert.deepEqual(readChats(now).map(c => c.id), ["other", "news"]);
assert.deepEqual(readChats(now)[1].article, {id:7, title:"Apple story"});
assert(saveChat(chat("news", [...turn("Q1", now+DAY-5000), ...turn("Q3", now+DAY)], {article:{id:7, title:"Apple story"}}), now));
assert.deepEqual(readChats(now).map(c => [c.id, c.messages.length]), [["news", 4], ["other", 2]]);
assert(deleteChat("news", now));
assert.deepEqual(readChats(now).map(c => c.id), ["other"]);

// The one conversation of earlier versions becomes a chat of its own, once.
db.set(CHAT_KEY, JSON.stringify(turn("Old question", now+DAY-9000)));
assert.deepEqual(readChats(now).map(c => c.title), ["Chat other", "Old question"]);
assert(!db.has(CHAT_KEY));
assert.equal(readChats(now).length, 2);

// When the browser store is full, the oldest chat goes and the new answer is kept.
const setItem = localStorage.setItem;
localStorage.setItem = (key, value) => { if (value.length > 900) throw new Error("Quota"); setItem(key, value); };
assert(saveChat(chat("new", turn("Q4", now+DAY)), now));
assert.equal(readChats(now)[0].id, "new");
localStorage.setItem = setItem;

assert.equal(chatTitle("  Short \n title "), "Short title");
assert(chatTitle("word ".repeat(40)).length <= 70);
db.clear();
db.set(CHATS_KEY, JSON.stringify([chat("a", turn(2, now + DAY + 1)), {id:5}, null]));
assert.deepEqual(readChats(now), []);
db.set(CHATS_KEY, "broken");
assert.deepEqual(readChats(), []);
assert.equal(db.size, 0);
globalThis.localStorage = undefined;
assert.equal(saveChat(chat("a", records)), false);
assert.deepEqual(readChats(), []);
console.log("History expiry, separate chats, retention cap, citation privacy and blocked storage passed.");
