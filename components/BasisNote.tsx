import type { Article } from "../lib/api";

/** Tell readers when a briefing had only a headline behind it. */
export default function BasisNote({ article, compact = false }: { article: Article; compact?: boolean }) {
  if (article.analysis_basis !== "title") return null;
  return <p className={`basis-note${compact ? " compact" : ""}`}>
    <strong>Based on the headline only.</strong>
    {!compact && " Synaptix couldn’t read the full story, so this briefing may miss or misjudge details. Check the original source."}
  </p>;
}
