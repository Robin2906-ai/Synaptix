import type {SourceArticle} from "./api";

export type Message = {
  role: "user" | "assistant";
  content: string;
  sources?: SourceArticle[];
  expires: number;
};

export const CHAT_KEY = "synaptix-chat-v1";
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

export function readChat(now = Date.now()): Message[] {
  try {
    const raw = localStorage.getItem(CHAT_KEY);
    if (!raw) return [];
    let parsed: unknown;
    try { parsed = JSON.parse(raw); } catch { parsed = []; }
    const result = pairs(parsed, now);
    const clean = JSON.stringify(result);
    if (!result.length) localStorage.removeItem(CHAT_KEY);
    else if (clean !== raw) localStorage.setItem(CHAT_KEY, clean);
    return result;
  } catch { return []; }
}

export function saveChat(messages: Message[]) {
  try {
    const result = pairs(messages, Date.now());
    if (result.length) localStorage.setItem(CHAT_KEY, JSON.stringify(result));
    else localStorage.removeItem(CHAT_KEY);
    return true;
  } catch { return false; }
}
