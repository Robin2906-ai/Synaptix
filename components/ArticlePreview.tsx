import { readTime } from "../lib/readTime";
import type { Article, SourceArticle } from "../lib/api";
import type { ReadingLevel } from "../lib/readingLevel";
import ReadAloud from "./ReadAloud";
import ArticleImage from "./ArticleImage";
import BasisNote from "./BasisNote";
import { topicStyle } from "../lib/posters";

export function safeLink(url: string) {
  try {
    const parsed = new URL(url);
    return (parsed.protocol === "http:" || parsed.protocol === "https:") && !parsed.username && !parsed.password ? parsed.href : null;
  } catch {
    return null;
  }
}

/** Without a reading level, both explanations are included. */
export function briefingText(article: Article, level?: ReadingLevel) {
  const body = level ? [levelBody(article, level).text] : [article.ai_summary, article.beginner_explanation];
  return [article.title, ...body, article.why_it_matters]
    .filter(Boolean).join(".\n\n");
}

/** The main text at a reading level, using the other one when it is missing. */
export function levelBody(article: Article, level: ReadingLevel) {
  const simple = level === "simple" ? article.beginner_explanation || !article.ai_summary
    : !article.ai_summary && article.beginner_explanation;
  return simple ? { title: "Explained simply", text: article.beginner_explanation }
    : { title: "The big picture", text: article.ai_summary };
}

export default function ArticlePreview({ article, source, onRead, onAsk, onClose, loading = false }: {
  article: Article | null;
  source?: SourceArticle | null;
  onRead?: () => void;
  onAsk?: () => void;
  onClose?: () => void;
  loading?: boolean;
}) {
  const title = article?.title ?? source?.title;
  const url = article?.url ?? source?.url;
  const href = url ? safeLink(url) : null;

  if (!title) return null;
  return (
    <details className="article-preview rail-card" open>
      <summary>Story preview</summary>
      <div className="preview-heading">
        <span className="category-label" style={topicStyle(article?.category ?? source?.category)}>{article?.category ?? source?.category ?? "Technology"}</span>
        {onClose && <button className="preview-close" type="button" onClick={onClose} aria-label="Close preview">×</button>}
      </div>
      {article && <ArticleImage article={article} className="preview-photo" />}
      <h2>{title}</h2>
      <p className="muted">{article?.source ?? source?.source}
        {article?.published_at ? ` · ${new Date(article.published_at).toLocaleDateString()}` : ""}{article && ` · ${readTime(article)}`}</p>
      {article && <BasisNote article={article} />}
      {loading && <p role="status">Loading story context…</p>}
      {article && <>
        <p>{article.ai_summary ?? article.beginner_explanation ?? "No summary available."}</p>
        {article.why_it_matters && <><h3>Why it matters</h3><p>{article.why_it_matters}</p></>}
        <ReadAloud key={article.id} text={briefingText(article)} />
      </>}
      {!article && !loading && <p>Source metadata only. Read the original report for full context.</p>}
      <div className="preview-actions">
        {onRead && <button type="button" className="secondary-button" onClick={onRead}>Open story</button>}
        {onAsk && <button type="button" className="primary-button" onClick={onAsk}>Ask AI</button>}
        {href && <a className="original-link" href={href} target="_blank" rel="noopener noreferrer">Original source ↗</a>}
      </div>
    </details>
  );
}
