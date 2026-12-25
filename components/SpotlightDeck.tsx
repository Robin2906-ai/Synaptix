"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import type { Article } from "../lib/api";
import ArticleImage from "./ArticleImage";
import { LiquidHeart } from "./MotionControls";

const INTERVAL = 10000;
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

export default function SpotlightDeck({ articles, index, select, open, ask, saved, bookmark, reference, research }: {
  articles: Article[]; index: number; select: (id: number) => void; open: (article: Article) => void;
  ask: (article: Article) => void; saved: number[]; bookmark: (id: number) => void;
  reference: (article: Article) => string;
  research: (prompt: string) => void;
}) {
  const article = articles[index];
  const [lens, setLens] = useState(0);
  const [auto, setAuto] = useState(false);
  const [prompt, setPrompt] = useState("");
  const [hover, setHover] = useState(false);
  const [focus, setFocus] = useState(false);
  const reduce = useSyncExternalStore(subscribeMotion, motionSnapshot, serverMotion);
  const visible = useSyncExternalStore(subscribeVisibility, visibleSnapshot, serverVisible);
  const touch = useRef<{x: number; y: number} | null>(null);
  const nextId = articles[(index + 1) % articles.length]?.id;
  const playing = auto && visible && !hover && !focus && !reduce && articles.length > 1;
  useEffect(() => {
    if (!playing || nextId == null) return;
    const timer = window.setTimeout(() => select(nextId), INTERVAL);
    return () => window.clearTimeout(timer);
  }, [playing, nextId, select]);
  if (!article) return null;
  function step(direction: number) {
    setAuto(false);
    const next = articles[(index + direction + articles.length) % articles.length];
    if (next) select(next.id);
  }
  function choose(id: number) { setAuto(false); select(id); }
  const text = article[LENSES[lens][1]] ?? "This context is not yet available. Open the full story for more information.";
  return <section className="spotlight-deck" aria-label="Top story spotlight" tabIndex={0}
    onKeyDown={event => { if (event.target !== event.currentTarget) return; if (event.key === "ArrowLeft" || event.key === "ArrowRight") {event.preventDefault(); step(event.key === "ArrowLeft" ? -1 : 1);} }}
    onPointerEnter={event => {if (event.pointerType === "mouse") setHover(true);}} onPointerLeave={() => setHover(false)}
    onFocusCapture={() => setFocus(true)} onBlurCapture={e => { if (!(e.relatedTarget instanceof Node) || !e.currentTarget.contains(e.relatedTarget)) setFocus(false); }}>
    <div className="deck-heading"><div><span className="deck-dot" aria-hidden="true"/><h2>Top stories</h2></div>
      <div className="deck-controls">
        {articles.length > 1 && <><span className="featured-position" aria-live={playing ? "off" : "polite"}>{index + 1} / {articles.length}</span>
        {!reduce && <button className="deck-play" aria-label={auto ? "Pause automatic story rotation" : "Play automatic story rotation"} aria-pressed={auto} onClick={() => setAuto(!auto)}>{auto ? "Ⅱ" : "▷"}</button>}
        <button aria-label="Previous featured story" onClick={() => step(-1)}>‹</button><button aria-label="Next featured story" onClick={() => step(1)}>›</button></>}
      </div>
    </div>
    <div className="deck-layout">
      <article className="deck-lead featured-card" key={article.id}
        onTouchStart={event => {const t=event.touches[0]; touch.current={x:t.clientX,y:t.clientY};}}
        onTouchEnd={event => {const start=touch.current,t=event.changedTouches[0];touch.current=null;if(start && Math.abs(t.clientX-start.x)>55 && Math.abs(t.clientX-start.x)>Math.abs(t.clientY-start.y)*1.5)step(t.clientX<start.x?1:-1);}}>
        <div className="magazine-cover">
          <ArticleImage article={article} priority className="deck-photo" />
          <div className="deck-lead-content">
          <div className="deck-meta"><span>{article.category ?? "Technology"}</span><button aria-pressed={saved.includes(article.id)} aria-label={saved.includes(article.id) ? "Remove bookmark" : "Bookmark article"} onClick={() => bookmark(article.id)}><LiquidHeart active={saved.includes(article.id)} /></button></div>
          <div className="deck-source">{article.source} · {reference(article)}</div>
          <button className="card-headline" onClick={() => open(article)}>{article.title}</button>
          </div>
        </div>
        <div className="magazine-brief">
          <div className="lens-switch" role="group" aria-label="Story perspective">{LENSES.map(([label],i) => <button aria-pressed={i===lens} key={label} onClick={() => {setLens(i);setAuto(false);}}>{label}</button>)}</div>
          <p className="lens-copy" key={`${article.id}-${lens}`}>{text}</p>
          <div className="deck-actions"><button className="deck-primary" onClick={() => open(article)}>Read story <span>↗</span></button><button className="deck-secondary" onClick={() => ask(article)}>✳ Ask AI</button></div>
        </div>
        {playing && <div className="deck-progress" key={`${article.id}-${playing}`} aria-hidden="true"><i/></div>}
      </article>
      <div className="magazine-side">
      <aside className="deck-queue" aria-label="Briefing story selector">
        <div className="queue-heading"><h3>Latest headlines</h3><span>Choose a story</span></div>
        {articles.map((item, i) => <button key={item.id} className="queue-item" aria-pressed={i===index} aria-label={`Preview ${item.title}`} onClick={() => choose(item.id)}>
          <div className="queue-copy"><span>{item.source} · {reference(item)}</span><strong>{item.title}</strong></div>
          <ArticleImage article={item} compact className="queue-photo" />
        </button>)}
      </aside>
      <section className="research-panel" aria-label="Synaptix AI research">
        <div className="research-title"><span aria-hidden="true">✳</span> Synaptix AI</div>
        <h3>There&apos;s more to<br /> every headline.</h3>
        <form onSubmit={event => {event.preventDefault(); if(prompt.trim()) research(prompt.trim());}}>
          <input value={prompt} onChange={event => setPrompt(event.target.value)} maxLength={5000} placeholder="What are you curious about?" aria-label="Ask Synaptix AI" />
          <button type="submit" disabled={!prompt.trim()} aria-label="Open research assistant">↗</button>
        </form>
        <button className="research-suggestion" type="button" onClick={() => research("What are the most important technology developments in the latest news, and why?")}>Explore today&apos;s biggest developments <span aria-hidden="true">→</span></button>
      </section>
      </div>
    </div>
  </section>;
}
