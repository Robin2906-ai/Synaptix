// The sample is opt-in and limited to the development server. A failed
// live request must never silently substitute illustrative data.
import * as live from "./api";
export type { Article, NewsHealth, NewsSearchRequest, SourceArticle } from "./api";
export { ChatRequestError } from "./api";

export const sampleMode = process.env.NODE_ENV === "development" && process.env.NEXT_PUBLIC_SYNAPTIX_SAMPLE === "1";

// Keep illustrative stories outside the production client bundle.
type Edition = Pick<typeof live, "getArticles" | "getNewsHealth" | "searchNews" | "getArticle" | "askTechAI">;
async function edition(): Promise<Edition> {
  return sampleMode ? import("./sample") : live;
}

export const getArticles: Edition["getArticles"] = async (...args) => (await edition()).getArticles(...args);
export const getNewsHealth: Edition["getNewsHealth"] = async (...args) => (await edition()).getNewsHealth(...args);
export const searchNews: Edition["searchNews"] = async (...args) => (await edition()).searchNews(...args);
export const getArticle: Edition["getArticle"] = async (...args) => (await edition()).getArticle(...args);
export const askTechAI: Edition["askTechAI"] = async (...args) => (await edition()).askTechAI(...args);
