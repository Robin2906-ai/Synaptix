import assert from "node:assert/strict";
import { smallTalk } from "../lib/smallTalk.ts";

for (const message of ["hey", "Hey!", " hello there ", "Hi 👋", "good morning", "Thanks!", "thank you so much", "bye", "How are you?", "what’s up", "who are you?", "help"]) {
  assert.equal(typeof smallTalk(message), "string", message);
}
// Anything that asks something real still reaches the assistant.
for (const message of ["", "?", "what", "why", "hey, how do GPUs work?", "thanks, and what about Samsung?", "hi-tech news", "help me understand passkeys", "what are you reading about NVIDIA", "ok"]) {
  assert.equal(smallTalk(message), null, message);
}
console.log("Small talk checks passed.");
