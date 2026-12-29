const REPLIES: [RegExp, string][] = [
  [/^(?:hey|hi|hii+|hello|hiya|yo|greetings|good (?:morning|afternoon|evening))(?: there| synaptix| everyone)?$/,
    "Hello! Ask me about a technology story, a company or a topic such as AI, chips or cybersecurity."],
  [/^(?:thanks|thank you|thx|ty|cheers)(?: so much| very much| a lot)?$/,
    "You’re welcome! Ask another question whenever you like."],
  [/^(?:bye|goodbye|good night|see you|see ya)(?: later)?$/,
    "Goodbye! Your briefing will be here when you come back."],
  [/^(?:how are you(?: doing)?(?: today)?|how(?:'s| is) it going|what'?s up|sup)$/,
    "Ready to help! What would you like to know about technology today?"],
  [/^(?:who are you|what are you|what can you do|what do you do|help|help me)$/,
    "I’m Synaptix AI. I answer technology questions and show the stories I used. Open a story and choose Ask AI to talk about it, or ask me something like “What is happening in cybersecurity?”"],
];

/** A ready reply when the whole message is a greeting or thanks. Such a message needs no search. */
export function smallTalk(message: string): string | null {
  const plain = message.toLowerCase().replace(/’/g, "'").replace(/[^\p{L}\p{N}' ]+/gu, " ").replace(/\s+/g, " ").trim();
  return REPLIES.find(([pattern]) => pattern.test(plain))?.[1] ?? null;
}
