"use client";

import { useEffect, useRef } from "react";
import type { Article } from "../lib/api";
import { headlineSize, toneStyle, tornPath } from "../lib/posters";
import { readTime } from "../lib/readTime";
import Ink from "./Ink";
import { LiquidHeart } from "./MotionControls";
import PosterArt, { useStoryPrint } from "./PosterArt";

/** Move the picture and the paper by different amounts, as if they were separate sheets. */
function useDepth(enabled: boolean) {
  const cover = useRef<HTMLElement>(null);
  useEffect(() => {
    const element = cover.current;
    if (!element || !enabled || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const goal = { x: 0, y: 0, scroll: 0 }, now = { x: 0, y: 0, scroll: 0 };
    let frame = 0;
    function draw() {
      frame = 0;
      let moving = false;
      for (const key of ["x", "y", "scroll"] as const) {
        const gap = goal[key] - now[key];
        now[key] = Math.abs(gap) < .002 ? goal[key] : now[key] + gap * .12;
        moving ||= now[key] !== goal[key];
      }
      element!.style.setProperty("--dx", now.x.toFixed(3));
      element!.style.setProperty("--dy", now.y.toFixed(3));
      element!.style.setProperty("--scroll", now.scroll.toFixed(3));
      if (moving) frame = requestAnimationFrame(draw);
    }
    const start = () => { frame ||= requestAnimationFrame(draw); };
    function point(event: PointerEvent) {
      if (event.pointerType !== "mouse") return;
      goal.x = event.clientX / innerWidth * 2 - 1;
      goal.y = event.clientY / innerHeight * 2 - 1;
      start();
    }
    function rest() { goal.x = goal.y = 0; start(); }
    function scroll() {
      const next = Math.min(1, Math.max(0, scrollY / element!.offsetHeight));
      if (next === goal.scroll) return;
      goal.scroll = next;
      start();
    }
    element.addEventListener("pointermove", point);
    element.addEventListener("pointerleave", rest);
    window.addEventListener("scroll", scroll, { passive: true });
    return () => {
      cancelAnimationFrame(frame);
      element.removeEventListener("pointermove", point);
      element.removeEventListener("pointerleave", rest);
      window.removeEventListener("scroll", scroll);
      for (const name of ["--dx", "--dy", "--scroll"]) element.style.removeProperty(name);
    };
  }, [enabled]);
  return cover;
}

export default function PosterFront({ stories, motion, saved, bookmark, open, ask, reference, quick, sample }: {
  /** The cover story, then the posters below it. */
  stories: Article[]; motion: boolean; saved: number[]; sample: boolean;
  bookmark: (id: number) => void; open: (article: Article) => void; ask: (article: Article) => void;
  reference: (article: Article) => string; quick: () => void;
}) {
  const cover = useDepth(motion);
  const printOf = useStoryPrint();
  const [lead, ...others] = stories;
  if (!lead) return null;
  const topic = (story: Article) => story.category ?? "Technology";
  const save = (story: Article) => <button type="button" className="poster-save" aria-pressed={saved.includes(story.id)}
    aria-label={saved.includes(story.id) ? "Remove bookmark" : "Bookmark article"} onClick={() => bookmark(story.id)}>
    <LiquidHeart active={saved.includes(story.id)} /></button>;

  return <section className="poster-front" aria-label="Top stories">
    <article className="poster poster-cover" ref={cover} style={toneStyle(printOf(lead))}>
      <PosterArt article={lead} print={printOf(lead)} eager />
      <div className="poster-words">
        <p className="poster-topic">{sample && <span>Sample edition</span>}{topic(lead)}</p>
        <h2><button type="button" className="poster-headline" data-size={headlineSize(lead.title)}
          onClick={() => open(lead)}>{lead.title}</button></h2>
      </div>
      <div className="poster-paper" aria-hidden="true" style={{ clipPath: tornPath(lead.id) }} />
      <div className="poster-foot">
        <p>{lead.ai_summary ?? lead.beginner_explanation ?? "Read the story for more information."}</p>
        <div className="poster-actions">
          <button type="button" className="poster-pill" onClick={() => open(lead)}>Read the story</button>
          <button type="button" className="poster-line" onClick={() => ask(lead)}><Ink name="ai" size={17} /> Ask AI</button>
          {save(lead)}
        </div>
        <div className="poster-side">
          <button type="button" className="poster-line quick-start" onClick={quick}><Ink name="layers" size={17} /> 60-second edition</button>
          <small>{lead.source} · {reference(lead)} · {readTime(lead)}</small>
        </div>
      </div>
    </article>
    {others.map((story, index) => {
      const print = printOf(story), left = index % 2 === 0;
      return <article key={story.id} className="poster poster-band" data-left={left}
        style={{ ...toneStyle(print), clipPath: tornPath(story.id) }}>
        <PosterArt article={story} print={print} left={left} />
        <div className="poster-words">
          <p className="poster-topic">{topic(story)}</p>
          <h2><button type="button" className="poster-headline" data-size={headlineSize(story.title)}
            onClick={() => open(story)}>{story.title}</button></h2>
          <div className="poster-actions">
            <button type="button" className="poster-pill" onClick={() => open(story)}
              aria-label={`Read the story: ${story.title}`}>Read the story</button>
            {save(story)}
          </div>
          <small>{story.source} · {reference(story)} · {readTime(story)}</small>
        </div>
      </article>;
    })}
  </section>;
}
