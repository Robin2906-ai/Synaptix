import type {SourceArticle} from "./api";

export type Message = {
  role: "user" | "assistant";
  content: string;
  sources?: SourceArticle[];
  expires: number;
};

/** One conversation. A chat about a story keeps that story, so its questions stay together. */
export type Chat = {
  id: string;
  title: string;
  article?: { id: number; title: string };
  messages: Message[];
};

export const CHATS_KEY = "synaptix-chats-v2";
/** The single conversation of earlier versions. It becomes the first saved chat. */
export const CHAT_KEY = "synaptix-chat-v1";
export const MAX_CHATS = 100;
export const DAY = 24 * 60 * 60 * 1000;
export function turnExpiry() { return Date.now() + DAY; }

export function fresh(messages: Message[], now = Date.now()) {
  return messages.filter(m => m.expires > now && m.expires <= now + DAY);
}

function citation(s: SourceArticle): SourceArticle[] {
  if (!s || !Number.isInteger(s.number) || !Number.isInteger(s.article_id)
    || typeof s.title !== "string" || typeof s.source !== "string" || typeof s.url !== "string") return [];
  try {
    const link = new URL(s.url);
    if (!["http:", "https:"].includes(link.protocol) || link.username || link.password) return [];
  } catch { return []; }
  // Project explicitly: web extraction payloads and provider metadata stay out of storage.
  return [{number:s.number, article_id:s.article_id, title:s.title, source:s.source,
    url:s.url, category:typeof s.category === "string" ? s.category : "",
    type:typeof s.type === "string" ? s.type : undefined, distance:null,
    ...(typeof s.quote === "string" && s.quote && s.quote.length <= 300 ? {quote:s.quote} : {})}];
}

function pairs(items: unknown, now: number): Message[] {
  if (!Array.isArray(items)) return [];
  const result: Message[] = [];
  for (let i = 0; i + 1 < items.length; i += 2) {
    const q = items[i], a = items[i+1];
    if (q?.role !== "user" || a?.role !== "assistant" ||
      typeof q.content !== "string" || typeof a.content !== "string" ||
      !Number.isSafeInteger(a.expires) || q.expires !== a.expires ||
      a.expires <= now || a.expires > now + DAY) continue;
    result.push({role:"user", content:q.content, expires:q.expires},
      {role:"assistant", content:a.content, expires:a.expires,
        sources:Array.isArray(a.sources) ? a.sources.flatMap(citation) : []});
  }
  return result.slice(-100);
}

export function newChatId() {
  return Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
}

/** The story, or the first question, in one short line. */
export function chatTitle(text: string) {
  const line = text.replace(/\s+/g, " ").trim();
  return line.length <= 70 ? line : line.slice(0, 69).replace(/\s+\S*$/, "") + "…";
}

function lastTurn(chat: Chat) { return chat.messages.at(-1)?.expires ?? 0; }

/** Newest conversation first. Each turn expires by itself, and an empty chat disappears. */
function clean(items: unknown, now: number): Chat[] {
  if (!Array.isArray(items)) return [];
  const seen = new Set<string>();
  return items.flatMap((item): Chat[] => {
    if (typeof item?.id !== "string" || !item.id || item.id.length > 40 || seen.has(item.id)) return [];
    const messages = pairs(item.messages, now);
    if (!messages.length) return [];
    seen.add(item.id);
    const story = item.article;
    return [{ id: item.id, title: chatTitle(typeof item.title === "string" && item.title.trim() ? item.title : messages[0].content),
      ...(Number.isInteger(story?.id) && story.id > 0 && typeof story.title === "string"
        ? { article: { id: story.id, title: story.title.slice(0, 300) } } : {}), messages }];
  }).sort((a, b) => lastTurn(b) - lastTurn(a)).slice(0, MAX_CHATS);
}

function parsed(key: string): unknown {
  const raw = localStorage.getItem(key);
  if (!raw) return [];
  try { return JSON.parse(raw); } catch { return []; }
}

function store(chats: Chat[]) {
  // A full browser store gives up the oldest chat, never the newest.
  for (let kept = chats; ; kept = kept.slice(0, -1)) {
    if (!kept.length) { localStorage.removeItem(CHATS_KEY); return !chats.length; }
    const value = JSON.stringify(kept);
    if (value === localStorage.getItem(CHATS_KEY)) return true;
    try { localStorage.setItem(CHATS_KEY, value); return true; } catch { /* Try with one chat fewer. */ }
  }
}

export function readChats(now = Date.now()): Chat[] {
  try {
    const earlier = pairs(parsed(CHAT_KEY), now);
    const saved = parsed(CHATS_KEY);
    const chats = clean([...(Array.isArray(saved) ? saved : []),
      ...(earlier.length ? [{ id: "earlier", title: earlier[0].content, messages: earlier }] : [])], now);
    if (store(chats)) localStorage.removeItem(CHAT_KEY);
    return chats;
  } catch { return []; }
}

/** Save one conversation without touching the others, which another tab may have changed. */
export function saveChat(chat: Chat, now = Date.now()) {
  try { return store(clean([chat, ...readChats(now).filter(other => other.id !== chat.id)], now)); } catch { return false; }
}

export function deleteChat(id: string, now = Date.now()) {
  try { return store(readChats(now).filter(chat => chat.id !== id)); } catch { return false; }
}
