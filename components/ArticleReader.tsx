"use client";

import { useEffect, useRef, useState } from "react";
import { sampleMode, type Article } from "../lib/edition";
import { formatDate } from "../lib/dates";
import { setReadingLevel, useReadingLevel } from "../lib/readingLevel";
import { readTime } from "../lib/readTime";
import { setTextSize, useTextSize } from "../lib/textSize";
import ArticleImage from "./ArticleImage";
import { briefingText, levelBody } from "./ArticlePreview";
import BasisNote from "./BasisNote";
import Ink from "./Ink";
import { LiquidHeart, MagneticButton } from "./MotionControls";
import OriginalSource from "./OriginalSource";
import ReadingTools from "./ReadingTools";
import PosterArt, { useStoryPrint } from "./PosterArt";
import SharePoster from "./SharePoster";
import ShareStory from "./ShareStory";
import { headlineSize, toneStyle, tornPath } from "../lib/posters";
import VideoBrief from "./VideoBrief";

/** Give this component a key of the article ID, so a text selection never outlives its story. */
export default function ArticleReader({ article, articles, saved, backLabel, onBack, onSave, onAsk, onOpen, onCompany }: {
  article: Article; articles: Article[]; saved: boolean; backLabel: string;
  onBack: () => void; onSave: () => void; onOpen: (article: Article) => void;
  onCompany: (name: string) => void;
  onAsk: (article: Article, excerpt?: string, question?: string) => void;
}) {
  const readerRef = useRef<HTMLElement | null>(null);
  const level = useReadingLevel();
  const textSize = useTextSize();
  const body = levelBody(article, level);
  const print = useStoryPrint()(article);
  const [selectedText, setSelectedText] = useState("");

  useEffect(() => {
    function inspectSelection() {
      const selection = window.getSelection();
      if (!selection || selection.isCollapsed || !readerRef.current ||
          !selection.anchorNode || !selection.focusNode ||
          !readerRef.current.contains(selection.anchorNode) ||
          !readerRef.current.contains(selection.focusNode)) {
        // Preserve the last valid selection for the explicitly labeled action.
        return;
      }
      setSelectedText(selection.toString().trim().slice(0, 1000));
    }
    document.addEventListener("selectionchange", inspectSelection);
    return () => document.removeEventListener("selectionchange", inspectSelection);
  }, []);

  return (
    <section className="reader" ref={readerRef} data-text-size={textSize} style={toneStyle(print)}>
      <header className="reader-hero">
      <PosterArt article={article} print={print} eager />
      <div className="reader-hero-words">
      <button
        className="back-button"
        onClick={onBack}
      >
        ← {backLabel}
      </button>

      <div className="card-meta">
        <span className="poster-topic">
          {article.category ?? "Technology"}
        </span>
        <span suppressHydrationWarning>
          {article.source} · {formatDate(article.published_at)} · {readTime(article)}
        </span>
      </div>

      <h1 data-size={headlineSize(article.title)}>{article.title}</h1>
      </div>
      </header>
      <div className="reader-page" style={{ clipPath: tornPath(article.id) }}>
      <div className="reader-body">
      <BasisNote article={article} />
      <ArticleImage article={article} priority className="reader-photo" />

      <div className="reader-actions">
        <MagneticButton className="primary-button" type="button" aria-label="Ask AI about this story" onClick={() => onAsk(article)}>
          <Ink name="ai" /> Ask AI
        </MagneticButton>

        <button
          className="secondary-button icon-action reader-save" type="button"
          title={saved ? "Saved" : "Save"}
          aria-pressed={saved}
          aria-label={saved ? "♥ Saved" : "♡ Save"}
          onClick={() => onSave()}
        >
          <LiquidHeart active={saved} />
        </button>
        <ShareStory article={article} />
        <SharePoster article={article} print={print} />
        <VideoBrief key={article.id} article={article} text={briefingText(article, level)} sample={sampleMode} onAsk={excerpt => onAsk(article, excerpt)} />
      </div>

      {selectedText && <div className="selection-ask">
        <span>Selected: “{selectedText}”</span>
        <button className="primary-button" type="button"
          onClick={() => onAsk(article, selectedText)}>✳ Ask AI about selection</button>
        <button className="secondary-button" type="button" onClick={() => {
          window.getSelection()?.removeAllRanges(); setSelectedText("");
        }}>Clear</button>
      </div>}

      <div className="reading-options">
        {article.ai_summary && article.beginner_explanation && <div className="reading-level" role="group" aria-label="Reading level">
          <button type="button" aria-pressed={level === "simple"} onClick={() => setReadingLevel("simple")}>Simple</button>
          <button type="button" aria-pressed={level === "standard"} onClick={() => setReadingLevel("standard")}>Standard</button>
        </div>}
        <div className="reading-level text-size" role="group" aria-label="Text size">
          {(["small", "normal", "large"] as const).map(size => (
            <button type="button" key={size} data-size={size} title={`Text size: ${size}`} aria-label={`${size[0].toUpperCase()}${size.slice(1)} text`}
              aria-pressed={textSize === size} onClick={() => setTextSize(size)}><span aria-hidden="true">A</span></button>
          ))}
        </div>
      </div>

      {[
        [body.title, body.text],
        ["Why it matters", article.why_it_matters],
      ].map(([title, content]) => (
        <section className="reader-section" key={title}>
          <h2>{title}</h2>
          <p>{content ?? "Not available yet."}</p>
        </section>
      ))}

      <OriginalSource key={article.id} article={article} sample={sampleMode} />
      <section className="reader-section">
        <h2>Companies and technologies</h2>
        <div className="card-tags">
          {[...new Set(article.companies)].map(name => (
            <button type="button" key={name} title={`More stories about ${name}`} onClick={() => onCompany(name)}>{name}</button>
          ))}
          {[...new Set(article.technologies)].map(name => <span key={name}>{name}</span>)}
        </div>
      </section>

      <button type="button" className="scenario-prompt" onClick={()=>{
        onAsk(article, "", "What might have happened if the main decision or finding in this story were different? Separate evidence from assumptions.");
      }}><Ink name="ai"/> Explore a what-if scenario <Ink name="arrow"/></button>
      <ReadingTools sample={sampleMode} article={article} articles={articles} open={onOpen} />
      </div>
      </div>

    </section>
  );
}
