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

function validSource(s: SourceArticle) {
  return s && Number.isInteger(s.number) && Number.isInteger(s.article_id)
    && typeof s.title === "string" && typeof s.url === "string"
    && typeof s.source === "string" && /^https?:\/\//i.test(s.url);
}

// Only complete pairs are stored. No drafts, beta keys, excerpts or stream buffers.
export function readChat(now = Date.now()): Message[] {
  try {
    const raw = localStorage.getItem(CHAT_KEY);
    if (!raw) return [];
    const items = JSON.parse(raw);
    const result: Message[] = [];
    if (Array.isArray(items)) {
      for (let i = 0; i + 1 < items.length; i += 2) {
        const q = items[i], a = items[i+1];
        if (q?.role !== "user" || a?.role !== "assistant" ||
          typeof q.content !== "string" || typeof a.content !== "string" ||
          !Number.isSafeInteger(a.expires) || q.expires !== a.expires ||
          a.expires <= now || a.expires > now + DAY) continue;
        result.push({role:"user", content:q.content, expires:q.expires},
          {role:"assistant", content:a.content, expires:a.expires,
            sources:Array.isArray(a.sources) ? a.sources.filter(validSource) : []});
      }
    }
    if (!result.length) localStorage.removeItem(CHAT_KEY);
    else if (items.length !== result.length) localStorage.setItem(CHAT_KEY, JSON.stringify(result));
    return result;
  } catch {
    try { localStorage.removeItem(CHAT_KEY); } catch { /* storage blocked */ }
    return [];
  }
}

export function saveChat(messages: Message[]) {
  try {
    if (messages.length) localStorage.setItem(CHAT_KEY, JSON.stringify(fresh(messages).slice(-100)));
    else localStorage.removeItem(CHAT_KEY);
    return true;
  } catch { return false; }
}
