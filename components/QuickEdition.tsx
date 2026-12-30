"use client";

import { useEffect, useRef, useState } from "react";
import type { Article } from "../lib/api";
import { headlineSize, toneStyle } from "../lib/posters";
import Ink from "./Ink";
import PosterArt, { useStoryPrint } from "./PosterArt";

const LENGTH = 60_000;
const LONGEST_STORY = 15_000;
const END_PRINT = 7;

/** The top stories as one-screen posters that take about a minute, with a real end. */
export default function QuickEdition({ stories, motion, close, open, ask }: {
  stories: Article[]; motion: boolean; close: () => void;
  open: (article: Article) => void; ask: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [step, setStep] = useState(0);
  const [automatic] = useState(() => motion && !window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const [paused, setPaused] = useState(false);
  const [holding, setHolding] = useState(false);
  const touch = useRef<{ x: number; y: number } | null>(null);
  const printOf = useStoryPrint();
  const story = stories[step];
  const print = story ? printOf(story) : END_PRINT;
  const running = automatic && !paused && !holding && !!story;
  const go = (next: number) => setStep(Math.min(stories.length, Math.max(0, next)));

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    // Closing with the browser's own Escape handling also returns focus.
    return () => element?.close();
  }, []);
  // A button that goes away or turns off must not take the arrow keys with it.
  useEffect(() => {
    const focused = document.activeElement;
    if (!dialog.current?.contains(focused) || focused?.matches(":disabled")) dialog.current?.focus();
  }, [step]);

  return <dialog ref={dialog} tabIndex={-1} className="quick-edition" aria-label="60-second edition" style={toneStyle(print)}
    onClose={event => { if (event.target === event.currentTarget && !event.currentTarget.open) close(); }}
    onKeyDown={event => {
      const move = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
      if (!move) return;
      event.preventDefault();
      go(step + move);
    }}
    onTouchStart={event => { const t = event.touches[0]; touch.current = { x: t.clientX, y: t.clientY }; setHolding(true); }}
    onTouchCancel={() => { touch.current = null; setHolding(false); }}
    onTouchEnd={event => {
      setHolding(false);
      const from = touch.current, to = event.changedTouches[0];
      touch.current = null;
      if (!from) return;
      const x = to.clientX - from.x, y = to.clientY - from.y;
      if (Math.max(Math.abs(x), Math.abs(y)) < 50) return;
      go(step + ((Math.abs(x) > Math.abs(y) ? x : y) < 0 ? 1 : -1));
    }}>
    <div className="quick-top">
      <div className="quick-progress" aria-hidden="true">
        {stories.map((item, index) => <i key={item.id} data-done={index < step || (index === step && !automatic)}>
          {index === step && automatic && <b style={{
            animationDuration: `${Math.min(LONGEST_STORY, LENGTH / stories.length)}ms`,
            animationPlayState: running ? "running" : "paused",
          }} onAnimationEnd={() => go(step + 1)} />}
        </i>)}
      </div>
      <div className="quick-tools">
        <span role="status">{story ? `${step + 1} of ${stories.length}` : "The end"}</span>
        {automatic && story && <button type="button" onClick={() => setPaused(!paused)}>{paused ? "Play" : "Pause"}</button>}
        <button type="button" aria-label="Close 60-second edition" onClick={() => dialog.current?.close()}><Ink name="close" /></button>
      </div>
    </div>
    {story ? <article className="quick-story" key={story.id}>
      <PosterArt article={story} print={print} eager />
      <div className="quick-words">
        <p className="poster-topic">{story.category ?? "Technology"}</p>
        <h2 data-size={headlineSize(story.title)}>{story.title}</h2>
        <p className="quick-summary">{story.ai_summary ?? story.beginner_explanation ?? "Read the story for more information."}</p>
        <button type="button" className="poster-pill" onClick={() => open(story)}>Read the story</button>
      </div>
    </article> : <div className="quick-story quick-end">
      <PosterArt article={stories[0]} print={END_PRINT} eager />
      <div className="quick-words">
        <h2 data-size="xl">You’re caught up</h2>
        <p className="quick-summary">{stories.length === 1 ? "That was the top story." : `Those were the ${stories.length} top stories.`} New ones appear here as they arrive.</p>
        <div className="poster-actions">
          <button type="button" className="poster-pill" onClick={ask}>Ask about today</button>
          <button type="button" className="poster-line" onClick={() => setStep(0)}>Start again</button>
        </div>
      </div>
    </div>}
    <div className="quick-steps">
      <button type="button" aria-label="Previous story" disabled={!step} onClick={() => go(step - 1)}><Ink name="left" /></button>
      <button type="button" aria-label="Next story" disabled={!story} onClick={() => go(step + 1)}><Ink name="right" /></button>
    </div>
  </dialog>;
}
