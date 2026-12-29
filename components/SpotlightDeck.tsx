"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useReadingLevel } from "../lib/readingLevel";
import { readTime } from "../lib/readTime";
import type { Article } from "../lib/api";
import ReadAloud from "./ReadAloud";
import Ink from "./Ink";
import ArticleImage from "./ArticleImage";
import { LiquidHeart } from "./MotionControls";

const INTERVAL = 9000;
const LENSES = [["Briefing", "ai_summary"], ["Explain simply", "beginner_explanation"], ["Why it matters", "why_it_matters"]] as const;
function subscribeMotion(listener: () => void) {
  const query = window.matchMedia("(prefers-reduced-motion: reduce)");
  query.addEventListener("change", listener);
  return () => query.removeEventListener("change", listener);
}
function motionSnapshot() { return window.matchMedia("(prefers-reduced-motion: reduce)").matches; }
function serverMotion() { return true; }
function subscribeVisibility(listener: () => void) {
  document.addEventListener("visibilitychange", listener);
  return () => document.removeEventListener("visibilitychange", listener);
}
function visibleSnapshot() { return document.visibilityState === "visible"; }
function serverVisible() { return false; }

export default function SpotlightDeck({ articles, index, select, motionEnabled, open, ask, saved, bookmark, reference, research }: {
  articles: Article[]; index: number; select: (id: number) => void; open: (article: Article) => void;
  ask: (article: Article) => void; saved: number[]; bookmark: (id: number) => void;
  motionEnabled: boolean;
  reference: (article: Article) => string;
  research: (prompt: string) => void;
}) {
  const article = articles[index];
  const level = useReadingLevel();
  // Follow the saved reading level until the reader picks a perspective here.
  const [picked, setLens] = useState<number | null>(null);
  const [listening, setListening] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [inView, setInView] = useState(false);
  const [holding, setHolding] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const expandButton = useRef<HTMLButtonElement>(null);
  const [prompt, setPrompt] = useState("");
  const [hover, setHover] = useState(false);
  const [focus, setFocus] = useState(false);
  const reduce = useSyncExternalStore(subscribeMotion, motionSnapshot, serverMotion);
  const visible = useSyncExternalStore(subscribeVisibility, visibleSnapshot, serverVisible);
  const touch = useRef<{x: number; y: number} | null>(null);
  const pointer = useRef<HTMLDivElement>(null);
  const nextId = articles[(index + 1) % articles.length]?.id;
  const motion = motionEnabled && !reduce;
  const rotating = motion && articles.length > 1;
  const playing = rotating && !listening && !prompt.trim() && visible && inView && !hover && !focus && !holding;

  useEffect(() => {
    const cover = pointer.current;
    if (!cover) return;
    const observer = new IntersectionObserver(([entry]) => {
      setInView(entry.intersectionRatio >= 0.2);
    }, { threshold: [0, 0.2] });
    observer.observe(cover);
    return () => observer.disconnect();
  }, [expanded]);

  useEffect(() => {
    if (expanded) dialog.current?.showModal();
  }, [expanded]);

  if (!article) return null;
  const lens = picked ?? (level === "simple" && article.beginner_explanation ? 1 : 0);
  function step(direction: number) {
    const next = articles[(index + direction + articles.length) % articles.length];
    if (next) select(next.id);
  }
  // Only render each story once, keeping the other headlines in edition order.
  const others = articles.filter(item => item.id !== article.id);
  function teaser(item: Article, compact = false) {
    return <article className="paper-teaser" key={item.id}>
      <div className="paper-copy">
        <span className="paper-topic">{item.category || "Technology"}</span>
        <h3><button type="button" onClick={()=>open(item)}>{item.title}</button></h3>
        {!compact && <p>{item.ai_summary || item.beginner_explanation}</p>}
        <div className="paper-time"><b>{readTime(item)}</b><span>{item.source}</span></div>
      </div>
      <button type="button" className="paper-art" aria-label={`Preview ${item.title}`}
        title="Preview as lead story" onClick={()=>{
          select(item.id);
          if (pointer.current && pointer.current.getBoundingClientRect().top < 0)
            pointer.current.scrollIntoView({block:"start",behavior:motion?"smooth":"instant"});
        }}>
        <ArticleImage article={item} compact className="queue-photo"/>
      </button>
    </article>;
  }
  const text = article[LENSES[lens][1]] ?? "This context is not yet available. Open the full story for more information.";
  const digest = articles.map((item, i) =>
    `Story ${i + 1} from ${item.source} — ${item.title}. ${item.ai_summary ?? ""}`
  ).join(" ");
  function changeView() {
    setFocus(false);
    if (expanded) dialog.current?.close();
    else setExpanded(true);
  }

  const poster = (
      <article className="deck-lead featured-card" data-motion={motion} data-rotating={rotating} data-playing={playing}
        onTouchCancel={() => { touch.current = null; setHolding(false); }}
        onTouchStart={event => {setHolding(true);const t=event.touches[0]; touch.current={x:t.clientX,y:t.clientY};}}
        onTouchEnd={event => {setHolding(false);const start=touch.current,t=event.changedTouches[0];touch.current=null;if(start && Math.abs(t.clientX-start.x)>55 && Math.abs(t.clientX-start.x)>Math.abs(t.clientY-start.y)*1.5)step(t.clientX<start.x?1:-1);}}>
        <div className="magazine-cover" ref={pointer}>
          <div className="cover-frame" key={article.id}>
            <button type="button" className="open-cover" aria-label="Read featured article" onClick={() => open(article)}>
            <ArticleImage article={article} priority className="deck-photo" />
            </button>
          </div>
          <div className="deck-meta"><span>{article.category ?? "Technology"}</span>
            <button type="button" ref={expandButton} className="focus-toggle" onClick={changeView}
              aria-label={expanded ? "Close focus view" : "Expand story in focus view"}
              title={expanded ? "Close focus view" : "Focus view"}>
              {expanded ? <Ink name="close"/> : <svg width="18" height="18" viewBox="0 0 24 24" stroke="currentColor"
                strokeWidth="2" strokeLinecap="round" fill="none" aria-hidden="true">
                <path d="M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6"/>
              </svg>}
            </button>
            <button aria-pressed={saved.includes(article.id)} aria-label={saved.includes(article.id) ? "Remove bookmark" : "Bookmark article"} onClick={() => bookmark(article.id)}><LiquidHeart active={saved.includes(article.id)} /></button></div>
          <div className="deck-lead-content" aria-live={playing ? "off" : "polite"} aria-atomic="true">
            <button className="card-headline" data-long={article.title.length > 70} onClick={() => open(article)}><span key={article.id}>{article.title}</span></button>
          </div>
        <div className="magazine-brief">
          <div className="lens-switch" role="group" aria-label="Story perspective">{LENSES.map(([label],i) => <button aria-pressed={i===lens} key={label} onClick={() => {setLens(i);}}>{label}</button>)}</div>
          <p className="lens-copy" key={`${article.id}-${lens}`}>{text}</p>
          <div className="paper-time"><b>{readTime(article)}</b><span>{article.source} · {reference(article)}</span></div>
          <div className="deck-actions"><button className="deck-primary" onClick={() => open(article)}>Read story <Ink name="arrow" size={17} /></button><button className="deck-secondary" onClick={() => ask(article)}><Ink name="ai" size={17} /> Ask AI</button></div>
        </div>
          {articles.length > 1 && <div className="cover-nav">
            <div className="story-segments" aria-hidden="true">
              {articles.map((item, i) => <i key={item.id} className={i===index ? "current" : ""}>
                {i === index && rotating && <b style={{animationDuration: INTERVAL + "ms", animationPlayState: playing ? "running" : "paused"}}
                  onAnimationEnd={() => { if (playing && nextId != null) select(nextId); }} />}
              </i>)}
            </div>
            <div className="deck-controls">
              <span className="featured-position" aria-live={playing ? "off" : "polite"}>{index + 1} / {articles.length}</span>
              <button aria-label="Previous featured story" onClick={() => step(-1)}><Ink name="left" /></button>
              <button aria-label="Next featured story" onClick={() => step(1)}><Ink name="right" /></button>
            </div>
          </div>}
        </div>
      </article>
  );

  return <section className="spotlight-deck" aria-label="Top story spotlight" tabIndex={0}
    onKeyDown={event => { if (event.target !== event.currentTarget && !expanded) return; if (event.key === "ArrowLeft" || event.key === "ArrowRight") {event.preventDefault(); step(event.key === "ArrowLeft" ? -1 : 1);} }}
    onPointerEnter={e => { if (e.pointerType === "mouse") setHover(true); }}
    onPointerLeave={() => setHover(false)}
    onFocusCapture={event => setFocus(event.target.matches(":focus-visible") && !event.target.matches(".focus-toggle, dialog"))} onBlurCapture={e => { if (!(e.relatedTarget instanceof Node) || !e.currentTarget.contains(e.relatedTarget)) setFocus(false); }}>
    <div className="section-rule queue-heading">
      <h2>Headlines</h2>
      <ReadAloud digest text={digest} onPlayback={setListening} />
    </div>
    <div className="paper-layout">
      {expanded ? <dialog className="story-focus" ref={dialog} aria-label="Featured story focus view"
        onClick={event => { if (event.target === event.currentTarget) event.currentTarget.close(); }}
        onClose={() => {
          setExpanded(false);
          setHover(!!pointer.current?.closest(".spotlight-deck")?.matches(":hover") && window.matchMedia("(hover: hover)").matches);
          setFocus(false);
          requestAnimationFrame(() => expandButton.current?.focus({preventScroll:true}));
        }}>{poster}</dialog> : poster}
      {others.length > 0 && <div className="paper-pair">
        {others.slice(0,2).map(item=>teaser(item))}
      </div>}
    </div>
    {others.length > 2 && <div className="paper-strip">
      {others.slice(2).map(item=>teaser(item,true))}
    </div>}
      <section className="research-panel" aria-label="Synaptix AI research">

        <form onSubmit={event => {event.preventDefault(); if(prompt.trim()) research(prompt.trim());}}>
          <Ink name="ai" size={18}/><input value={prompt} onChange={event => setPrompt(event.target.value)} maxLength={5000} placeholder="Ask about these stories…" aria-label="Ask Synaptix AI" />
          <button type="submit" disabled={!prompt.trim()} aria-label="Open research assistant"><Ink name="up" /></button>
        </form>
      </section>
  </section>;
}
