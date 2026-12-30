import type { SourceArticle } from "../lib/api";
import { topicStyle, tornPath } from "../lib/posters";
import { safeLink } from "./ArticlePreview";

/** The article's own sentence behind an answer. It comes from the stored article, never from the AI. */
export default function ProofClipping({ source, onSource }: { source: SourceArticle; onSource: (source: SourceArticle) => void }) {
  if (!source.quote) return null;
  const href = safeLink(source.url);
  return <figure className="proof" style={topicStyle(source.category)}>
    <div className="proof-paper" style={{ clipPath: tornPath(source.article_id, true) }}>
      <small>Found in the article</small>
      <blockquote cite={href ?? undefined}><mark>{source.quote}</mark></blockquote>
      <figcaption>
        <button type="button" onClick={() => onSource(source)}>{source.title}</button>
        {href ? <a href={href} target="_blank" rel="noopener noreferrer">Open at {source.source}</a> : <span>{source.source}</span>}
      </figcaption>
    </div>
  </figure>;
}
