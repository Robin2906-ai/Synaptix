import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { stripTypeScriptTypes } from "node:module";

const source = readFileSync(new URL("../lib/chatHistory.ts", import.meta.url), "utf8");
const {DAY, CHAT_KEY, saveChat, readChat} = await import("data:text/javascript;base64," +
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
assert(saveChat([...turn(0, now+DAY-1000), ...turn(1, now+DAY)]));
assert.doesNotMatch(db.get(CHAT_KEY), /password|never persist/);
assert.equal(readChat(now).length, 4);
assert.equal(readChat(now+DAY-1000)[0].content, "1");
assert.deepEqual(readChat(now+DAY), []);
assert.equal(db.size, 0);
const records = Array.from({length:53}, (_,i) => turn(i, now+DAY)).flat();
assert(saveChat([...records, {role:"user", content:"draft", expires:now+DAY}]));
assert.equal(readChat(now).length, 100);
assert.equal(readChat(now)[0].content, "3");
assert(!db.get(CHAT_KEY).includes("draft"));
db.set(CHAT_KEY, JSON.stringify(turn(2, now + DAY + 1)));
assert.deepEqual(readChat(now), []);
db.set(CHAT_KEY, "broken");
assert.deepEqual(readChat(), []);
assert.equal(db.size, 0);
globalThis.localStorage = undefined;
assert.equal(saveChat(records), false);
assert.deepEqual(readChat(), []);
console.log("History expiry, retention cap, citation privacy and blocked storage passed.");
