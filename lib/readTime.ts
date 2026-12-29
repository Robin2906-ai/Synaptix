import type {Article} from "./api";

// Estimate only what the reader will see in Synaptix, not the linked page.
export function readTime(article: Article) {
  // Readers see one explanation at a time; count the longer one.
  const [summary, simple] = [article.ai_summary ?? "", article.beginner_explanation ?? ""];
  const body = simple.length > summary.length ? simple : summary;
  const text = [article.title, body, article.why_it_matters]
    .filter(Boolean).join(" ");
  const words = text.match(/\S+/gu)?.length ?? 0;
  if (!words) return "";
  const seconds = Math.ceil(words * 60 / 220);
  return seconds < 60 ? Math.ceil(seconds / 5) * 5 + " sec read" : Math.round(seconds / 60) + " min read";
}
