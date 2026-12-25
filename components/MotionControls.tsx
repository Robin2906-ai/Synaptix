"use client";

import Ink from "./Ink";
import { useEffect, useLayoutEffect, useRef, useState, type ButtonHTMLAttributes, type CSSProperties, type PointerEvent as ReactPointerEvent } from "react";

/** Pointer-only attraction; layout and keyboard hit targets stay stationary. */
export function MagneticButton({ className = "", children, ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  const button = useRef<HTMLButtonElement>(null);
  function reset() { button.current?.style.setProperty("--mag-x", "0px"); button.current?.style.setProperty("--mag-y", "0px"); }
  function move(event: ReactPointerEvent<HTMLSpanElement>) {
    if (event.pointerType !== "mouse" || props.disabled || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const rect = event.currentTarget.getBoundingClientRect();
    const clamp = (x: number) => Math.max(-6, Math.min(6, x));
    button.current?.style.setProperty("--mag-x", clamp((event.clientX - rect.x - rect.width / 2) * .16) + "px");
    button.current?.style.setProperty("--mag-y", clamp((event.clientY - rect.y - rect.height / 2) * .18) + "px");
  }
  return <span className="magnetic-target" onPointerEnter={move} onPointerMove={move} onPointerLeave={reset} onPointerCancel={reset}>
    <button {...props} ref={button} className={`magnetic-button ${className}`} onBlur={reset}>{children}</button>
  </span>;
}

/** Hold for 800 ms, early release drains; short/keyboard activation offers confirm. */
export function HoldConfirmButton({ requiresConfirmation, disabled, onConfirm }: {
  requiresConfirmation: boolean; disabled?: boolean; onConfirm: () => void;
}) {
  const [holding, setHolding] = useState(false);
  const timer = useRef<number | null>(null);
  const completed = useRef(false);
  const pointer = useRef<number | null>(null);
  function cancel() {
    if (timer.current !== null) window.clearTimeout(timer.current);
    timer.current = null; pointer.current = null; setHolding(false);
  }
  useEffect(() => () => { if (timer.current !== null) window.clearTimeout(timer.current); }, []);
  useEffect(() => {
    if (disabled && timer.current !== null) {
      window.clearTimeout(timer.current); timer.current = null; pointer.current = null;
      const frame = requestAnimationFrame(() => setHolding(false));
      return () => cancelAnimationFrame(frame);
    }
  }, [disabled]);
  function start(event: ReactPointerEvent<HTMLButtonElement>) {
    if (disabled || !requiresConfirmation || !event.isPrimary || event.button !== 0) return;
    completed.current = false;
    pointer.current = event.pointerId;
    event.currentTarget.setPointerCapture(event.pointerId);
    setHolding(true);
    timer.current = window.setTimeout(() => {
      timer.current = null; pointer.current = null; completed.current = true;
      setHolding(false); onConfirm();
    }, 800);
  }
  return <button type="button" className="secondary-button hold-confirm" disabled={disabled}
    data-holding={holding} aria-label="New chat" title={requiresConfirmation ? "Hold to clear chat, or click to confirm" : "New chat"}
    onPointerDown={start}
    onPointerMove={event => {
      if (pointer.current !== event.pointerId) return;
      const r = event.currentTarget.getBoundingClientRect();
      if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) cancel();
    }}
    onPointerUp={cancel} onPointerCancel={cancel} onLostPointerCapture={cancel} onBlur={cancel}
    onContextMenu={event => event.preventDefault()}
    onClick={() => {
      if (completed.current) { completed.current = false; return; }
      if (!requiresConfirmation || window.confirm("Start a new chat? The current conversation will be cleared.")) onConfirm();
    }}>
    <span className="hold-fill" aria-hidden="true"/>
    <span className="hold-label">{holding ? "Hold to clear…" : requiresConfirmation ? "Hold: New chat" : "+ New chat"}</span>
  </button>;
}

/** Leading edge arrives first; trailing edge follows. Actual tab width is measured. */
export function GlideTabs({ categories, active, onChange }: {categories: string[]; active: string; onChange: (value: string) => void;}) {
  const track = useRef<HTMLDivElement>(null);
  const viewport = useRef<HTMLDivElement>(null);
  function nudge(direction: number) {
    const el = viewport.current;
    if (!el) return;
    el.scrollBy({
      left: direction * el.clientWidth * .72,
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth"
    });
  }
  const indicator = useRef<HTMLSpanElement>(null);
  const last = useRef<number | null>(null);
  useLayoutEffect(() => {
    const row = track.current, pill = indicator.current, view = viewport.current;
    if (!row || !pill || !view) return;
    function edges() {
      if (!view) return;
      view.dataset.before = String(view.scrollLeft > 2);
      view.dataset.after = String(view.scrollWidth - view.scrollLeft > view.clientWidth + 2);
    }
    view.addEventListener("scroll", edges, {passive: true});
    function measure() {
      edges();
      if (!row || !pill) return;
      const selected = row.querySelector<HTMLButtonElement>('[aria-pressed="true"]');
      if (!selected) { pill.style.opacity = "0"; return; }
      const left = selected.offsetLeft;
      pill.dataset.direction = last.current === null ? "initial" : left >= last.current ? "right" : "left";
      pill.style.left = left + "px";
      pill.style.right = row.clientWidth - left - selected.offsetWidth + "px";
      pill.style.opacity = "1";
      last.current = left;
    }
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(view);
    observer.observe(row);
    for (const element of row.querySelectorAll("button")) observer.observe(element);
    return () => {
      observer.disconnect();
      view.removeEventListener("scroll", edges);
    };
  }, [active, categories]);
  useLayoutEffect(() => {
    const selected = track.current?.querySelector<HTMLButtonElement>('[aria-pressed="true"]');
    const view = viewport.current;
    if (!selected || !view) return;
    const left = selected.offsetLeft - view.scrollLeft;
    if (left < 32 || left + selected.offsetWidth > view.clientWidth - 32) {
      view.scrollLeft = selected.offsetLeft - (view.clientWidth - selected.offsetWidth) / 2;
    }
  }, [active]);
  return <div className="topic-scroll">
    <button className="topic-back" type="button" aria-label="Previous topics" onClick={() => nudge(-1)}><Ink name="left" size={16} /></button>
    <div ref={viewport} className="category-tabs" role="group" aria-label="News category">
    <div className="tab-track" ref={track}>
      <span className="tab-pill" ref={indicator} aria-hidden="true"/>
      {categories.map(name => <button key={name} type="button" className={active === name ? "active" : ""}
        aria-pressed={active === name} onClick={() => onChange(name)}>{name}</button>)}
    </div>
    </div>
    <button className="topic-forward" type="button" aria-label="More topics" onClick={() => nudge(1)}><Ink name="right" size={16} /></button>
  </div>;
}

export function LiquidHeart({ active }: {active: boolean}) {
  return <span className="liquid-heart" data-active={active} aria-hidden="true">
    <span className="heart-outline">♡</span><span className="heart-fluid">♥</span><span className="heart-wave"/>
  </span>;
}

export function FeedSkeleton({ searching = false, featured = false }: {searching?: boolean; featured?: boolean}) {
  return <div className="skeleton-handoff" role="status" aria-label={searching ? "Searching articles" : "Loading your briefing"} aria-busy="true">
    <span className="sr-only">{searching ? "Searching the news database…" : "Loading your briefing…"}</span>
    {featured && <div className="news-card skeleton-card skeleton-featured" aria-hidden="true">
      <div className="skeleton-line short"/><div className="skeleton-line headline"/>
      <div className="skeleton-line wide"/><div className="skeleton-line medium"/><div className="skeleton-line short"/>
    </div>}
    <div className="news-grid" aria-hidden="true">
      {Array.from({ length: 4 }, (_, n) => <div className="news-card skeleton-card" key={n}>
        <div className="skeleton-line short"/><div className="skeleton-line headline"/>
        <div className="skeleton-line wide"/><div className="skeleton-line medium"/>
        <div className="skeleton-line short"/>
      </div>)}
    </div>
  </div>;
}

export function VelocitySlider({ value, onChange }: {value: number; onChange: (rate: number) => void;}) {
  const [tilt, setTilt] = useState(0);
  const last = useRef<{value: number; time: number} | null>(null);
  const settle = useRef<number | null>(null);
  useEffect(() => () => { if (settle.current !== null) window.clearTimeout(settle.current); }, []);
  const percent = (value - .75) / .75 * 100;
  const style = { "--range-percent": percent + "%", "--bubble-angle": tilt + "deg" } as CSSProperties;
  return <label className="velocity-slider">
    <span>Reading speed</span>
    <div className="velocity-track" style={style}>
      <output className="velocity-bubble" aria-hidden="true">{Number(value.toFixed(2))}×</output>
      <input type="range" min={.75} max={1.5} step={.05} value={value}
        aria-label="Reading speed" aria-valuetext={`${Number(value.toFixed(2))} times normal speed`}
        onChange={event => {
          const next = Number(event.target.value);
          const now = performance.now(), old = last.current;
          const speed = old ? (next - old.value) / Math.max(12, now - old.time) : (next - value) / 40;
          setTilt(Math.max(-18, Math.min(18, speed * 1100)));
          last.current = {value: next, time: now};
          if (settle.current !== null) window.clearTimeout(settle.current);
          settle.current = window.setTimeout(() => { setTilt(0); last.current = null; }, 160);
          onChange(next);
        }} />
    </div>
  </label>;
}
