import type { Article } from "../lib/api";
import { formatDate, relativeDate } from "../lib/dates";
import { readTime } from "../lib/readTime";
import ArticleImage from "./ArticleImage";
import BasisNote from "./BasisNote";
import Ink from "./Ink";
import { LiquidHeart } from "./MotionControls";
import { toneStyle, topicStyle } from "../lib/posters";
import { standfirst, type StoryLayout } from "../lib/spreads";
import { useStoryPrint } from "./PosterArt";

export default function StoryCard({ article, reference, previewed, bookmarked, onBookmark, onHeadline, onOpen, onCompany, onAsk, layout }: {
  article: Article; reference: Date | null; previewed?: boolean; bookmarked: boolean;
  onBookmark: () => void; onHeadline: () => void; onOpen: () => void;
  onCompany: (name: string) => void; onAsk: () => void;
  /** The place on a newspaper page. Search results have none and show every action. */
  layout?: StoryLayout;
}) {
  const printOf = useStoryPrint();
  if (layout) return <article className={`news-card paper-story paper-${layout}`}>
    <button className="card-visual" data-story-art={article.id} tabIndex={-1} aria-label={`Open ${article.title}`} onClick={onOpen}>
      <ArticleImage article={article} className="card-photo" />
    </button>
    <div className="paper-words">
      <span className="paper-topic">{article.category ?? "Technology"}</span>
      <button className="card-headline" onClick={onHeadline}>{article.title}</button>
      {layout !== "brief" && <p className="paper-standfirst">{standfirst(article.ai_summary ?? article.beginner_explanation ?? "", layout === "side" ? 170 : 0)}</p>}
      <BasisNote article={article} compact />
      <div className="paper-foot">
        <span className="paper-source"><span>{article.source}</span> · <time title={formatDate(article.published_at)} dateTime={article.published_at ?? undefined}>{relativeDate(article.published_at, reference)}</time> · <span>{readTime(article)}</span></span>
        <button className="story-ask" type="button" title="Ask AI" aria-label="Ask AI about this story" onClick={onAsk}><Ink name="ai" size={17} /></button>
        <button className="heart-button" type="button" aria-pressed={bookmarked} title={bookmarked ? "Remove bookmark" : "Bookmark"}
          aria-label={bookmarked ? "Remove bookmark" : "Bookmark article"} onClick={onBookmark}><LiquidHeart active={bookmarked} /></button>
      </div>
    </div>
  </article>;
  // Printed cards take their picture's colour. Beside a publisher photograph, the topic decides.
  return <article className="news-card editorial-card" data-previewed={previewed}
    style={article.image_url ? topicStyle(article.category) : toneStyle(printOf(article))}>
    <button className="card-visual" data-story-art={article.id} tabIndex={-1} aria-label={`Open ${article.title}`} onClick={onOpen}>
      <ArticleImage article={article} className="card-photo" />
    </button>
    <div className="story-content">
      <div className="card-meta">
        <span className="category-label" style={topicStyle(article.category)}>{article.category ?? "Technology"}</span>
        <button className="icon-button heart-button" type="button" aria-pressed={bookmarked}
          aria-label={bookmarked ? "Remove bookmark" : "Bookmark article"} onClick={onBookmark}><LiquidHeart active={bookmarked} /></button>
      </div>
      <button className="card-headline" aria-pressed={previewed} aria-controls={previewed === undefined ? undefined : "search-preview"} onClick={onHeadline}>{article.title}</button>
      <p className="card-summary">{article.ai_summary ?? article.beginner_explanation ?? "Read the story for more information."}</p>
      <div className="card-tags">{article.companies.slice(0, 3).map(name => <button key={name} onClick={() => onCompany(name)}>{name}</button>)}</div>
      <div className="story-source"><span>{article.source}</span><span className="source-separator" aria-hidden="true">·</span><time title={formatDate(article.published_at)} dateTime={article.published_at ?? undefined}>{relativeDate(article.published_at, reference)}</time><span>· {readTime(article)}</span></div>
      <BasisNote article={article} compact />
      <div className="card-footer">
        <button className="story-read" onClick={onOpen}>Read briefing <span aria-hidden="true">↗</span></button>
        <button className="story-ask" onClick={onAsk}><Ink name="ai" size={16} /> Ask AI</button>
      </div>
    </div>
  </article>;
}
