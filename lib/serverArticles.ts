import { cache } from "react";
import type { Article, ArticlesResponse } from "./api";

// The browser may use a relative address such as /api, which means nothing on the server.
function apiOrigin() {
  const shared = process.env.NEXT_PUBLIC_API_URL ?? "";
  return process.env.SYNAPTIX_INTERNAL_API_URL ?? (/^https?:/.test(shared) ? shared : "http://127.0.0.1:8000");
}

function request(path: string) {
  return fetch(apiOrigin() + path, { cache: "no-store", signal: AbortSignal.timeout(5000) });
}

/** The story, "missing" when it does not exist, or null when the news service cannot be reached. */
export const loadStory = cache(async (id: number): Promise<Article | "missing" | null> => {
  try {
    const response = await request(`/articles/${id}`);
    if (response.status === 404) return "missing";
    return response.ok ? await response.json() : null;
  } catch {
    return null;
  }
});

export async function loadLatest(limit: number): Promise<Article[]> {
  const response = await request(`/articles?limit=${limit}`);
  if (!response.ok) throw new Error("News service unavailable");
  return ((await response.json()) as ArticlesResponse).articles;
}
