"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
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
  const [lens, setLens] = useState(0);
  const [auto, setAuto] = useState(true);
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
  const rotating = motion && auto && articles.length > 1;
  const playing = rotating && visible && inView && !hover && !focus && !holding;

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
  function step(direction: number) {
    setAuto(false);
    const next = articles[(index + direction + articles.length) % articles.length];
    if (next) select(next.id);
  }
  function choose(id: number) { setAuto(false); select(id); }
  const text = article[LENSES[lens][1]] ?? "This context is not yet available. Open the full story for more information.";
  const digest = articles.map((item, i) =>
    `Story ${i + 1}, from ${item.source}. ${item.title}. ${item.ai_summary ?? ""}`
  ).join(" ");
  function changeView() {
    setHover(false);
    setFocus(false);
    if (expanded) dialog.current?.close();
    else setExpanded(true);
  }

  const poster = (
      <article className="deck-lead featured-card" data-motion={motion} data-rotating={rotating} data-playing={playing}
        onPointerMove={event => {
          if (event.pointerType === "mouse") {
            const target = event.target as Element;
            setHover(!!target.closest(".deck-lead-content, .magazine-brief, .deck-meta button, .cover-nav button:not(.deck-play)"));
          }
        }}
        onPointerLeave={() => setHover(false)}
        onTouchCancel={() => { touch.current = null; setHolding(false); }}
        onTouchStart={event => {setHolding(true);const t=event.touches[0]; touch.current={x:t.clientX,y:t.clientY};}}
        onTouchEnd={event => {setHolding(false);const start=touch.current,t=event.changedTouches[0];touch.current=null;if(start && Math.abs(t.clientX-start.x)>55 && Math.abs(t.clientX-start.x)>Math.abs(t.clientY-start.y)*1.5)step(t.clientX<start.x?1:-1);}}>
        <div className="magazine-cover" ref={pointer}
          onPointerMove={event => {
            if (!motion || !auto || event.pointerType !== "mouse" || !pointer.current) return;
            const rect = pointer.current.getBoundingClientRect();
            pointer.current.style.setProperty("--pan-x", (0.5 - (event.clientX - rect.x) / rect.width) * 24 + "px");
            pointer.current.style.setProperty("--pan-y", (0.5 - (event.clientY - rect.y) / rect.height) * 17 + "px");
          }}
          onPointerLeave={() => {
            pointer.current?.style.removeProperty("--pan-x");
            pointer.current?.style.removeProperty("--pan-y");
          }}>
          <div className="cover-frame" key={article.id}>
            <ArticleImage article={article} priority className="deck-photo" />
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
            <div className="deck-source" key={article.id}><b>{article.source}</b><i/>{reference(article)}</div>
            <button className="card-headline" onClick={() => open(article)}><span key={article.id}>{article.title}</span></button>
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
              {motion && <button className="deck-play" aria-label="Automatic story rotation"
                title={auto ? "Pause featured stories" : "Play featured stories"} aria-pressed={auto}
                onClick={() => { setFocus(false); setHover(false); setAuto(!auto); }}>
                <svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                  <path d={auto ? "M6 4h4v16H6zM14 4h4v16h-4z" : "M6 3l15 9-15 9z"}/>
                </svg>
              </button>}
              <button aria-label="Previous featured story" onClick={() => step(-1)}><Ink name="left" /></button>
              <button aria-label="Next featured story" onClick={() => step(1)}><Ink name="right" /></button>
            </div>
          </div>}
        </div>
        <div className="magazine-brief">
          <div className="lens-switch" role="group" aria-label="Story perspective">{LENSES.map(([label],i) => <button aria-pressed={i===lens} key={label} onClick={() => {setLens(i);setAuto(false);}}>{label}</button>)}</div>
          <p className="lens-copy" key={`${article.id}-${lens}`}>{text}</p>
          <div className="deck-actions"><button className="deck-primary" onClick={() => open(article)}>Read story <Ink name="arrow" size={17} /></button><button className="deck-secondary" onClick={() => ask(article)}><Ink name="ai" size={17} /> Ask AI</button></div>
        </div>
      </article>
  );

  return <section className="spotlight-deck" aria-label="Top story spotlight" tabIndex={0}
    onKeyDown={event => { if (event.target !== event.currentTarget && !expanded) return; if (event.key === "ArrowLeft" || event.key === "ArrowRight") {event.preventDefault(); step(event.key === "ArrowLeft" ? -1 : 1);} }}
    onPointerLeave={() => setHover(false)}
    onFocusCapture={event => setFocus(event.target.matches(":focus-visible") && !event.target.matches(".deck-play, .focus-toggle, dialog"))} onBlurCapture={e => { if (!(e.relatedTarget instanceof Node) || !e.currentTarget.contains(e.relatedTarget)) setFocus(false); }}>
    <div className="deck-layout">
      {expanded ? <dialog className="story-focus" ref={dialog} aria-label="Featured story focus view"
        onClick={event => { if (event.target === event.currentTarget) event.currentTarget.close(); }}
        onClose={() => {
          setExpanded(false);
          setHover(false);
          setFocus(false);
          requestAnimationFrame(() => expandButton.current?.focus({preventScroll:true}));
        }}>{poster}</dialog> : poster}
      <div className="magazine-side">
      <div className="queue-heading">
        <h2><Ink name="layers" size={20} />Top stories</h2>
        <ReadAloud digest text={digest} onStart={() => setAuto(false)} />
      </div>
      <aside className="deck-queue" aria-label="Briefing story selector">
        {articles.map((item, i) => <button key={item.id} className="queue-item" aria-pressed={i===index} aria-label={`Preview ${item.title}`} onClick={() => choose(item.id)}>
          <ArticleImage article={item} compact className="queue-photo" />
          <span className="queue-copy"><span>{item.source} · {reference(item)}</span><strong>{item.title}</strong></span>
        </button>)}
      </aside>
      <section className="research-panel" aria-label="Synaptix AI research">
        <div className="research-title"><Ink name="ai" size={21} /> Ask Synaptix</div>
        <form onSubmit={event => {event.preventDefault(); if(prompt.trim()) research(prompt.trim());}}>
          <input value={prompt} onChange={event => setPrompt(event.target.value)} maxLength={5000} placeholder="Ask about the news…" aria-label="Ask Synaptix AI" />
          <button type="submit" disabled={!prompt.trim()} aria-label="Open research assistant"><Ink name="up" /></button>
        </form>
        <button className="research-suggestion" type="button" onClick={() => research("What are the most important technology developments in the latest news, and why?")}>What matters today? <Ink name="arrow" size={15} /></button>
      </section>
      </div>
    </div>
  </section>;
}
