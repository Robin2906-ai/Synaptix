"use client";

import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import type { Article } from "../lib/api";

const MOTION = "(prefers-reduced-motion: reduce)";
const SPEED = 34; // px/sec, independent of display refresh rate

function subscribeMotion(listener: () => void) {
  const media = window.matchMedia(MOTION);
  media.addEventListener("change", listener);
  return () => media.removeEventListener("change", listener);
}
function reducedMotion() { return window.matchMedia(MOTION).matches; }
function serverMotion() { return false; }

function newestStories(articles: Article[]) {
  const seen = new Set<string>();
  const newest = [...articles].sort((a, b) =>
    (Date.parse(b.published_at ?? "") || 0) - (Date.parse(a.published_at ?? "") || 0));
  return newest.filter(article => {
    const key = article.url || String(article.id);
    if (!article.title.trim() || seen.has(key)) return false;
    seen.add(key);
    return true;
  }).slice(0, 10);
}

/** Quiet, fixed news wire. Real indexed articles only, no extra requests.
 * The duplicate is visual-only to make the scroll seamless; only the primary
 * group is keyboard/screen-reader accessible. */
export default function NewsReel({ articles, sourceActive, onOpen, playing, onPlayingChange }: {
  articles: Article[];
  sourceActive: boolean;
  onOpen: (article: Article) => void;
  playing: boolean;
  onPlayingChange: (value: boolean) => void;
}) {
  const stories = useMemo(() => newestStories(articles), [articles]);
  const rail = useRef<HTMLDivElement>(null);
  const primary = useRef<HTMLDivElement>(null);
  const [overflow, setOverflow] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const reduce = useSyncExternalStore(subscribeMotion, reducedMotion, serverMotion);
  const moving = playing && overflow && !hovered && !focused && !reduce;

  useEffect(() => {
    const element = rail.current;
    const group = primary.current;
    if (!element || !group) return;
    const measure = () => setOverflow(group.scrollWidth - element.clientWidth > 2);
    const frame = requestAnimationFrame(measure);
    const resize = new ResizeObserver(measure);
    resize.observe(element);
    resize.observe(group);
    return () => { cancelAnimationFrame(frame); resize.disconnect(); };
  }, [stories]);

  useEffect(() => {
    const element = rail.current;
    const group = primary.current;
    if (!moving || !element || !group) return;
    let frame = 0, last = 0;
    let position = element.scrollLeft;
    function tick(now: number) {
      if (!element || !group) return;
      const elapsed = last ? Math.min((now - last) / 1000, .05) : 0;
      last = now;
      if (!document.hidden) {
        const cycle = group.getBoundingClientRect().width;
        if (cycle > element.clientWidth + 2) {
          if (Math.abs(element.scrollLeft - position) > 2) position = element.scrollLeft;
          position = (position + SPEED * elapsed) % cycle;
          element.scrollLeft = position;
        }
      }
      frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [moving, stories]);

  if (!stories.length) return null;

  function storyLabel(article: Article) {
    return <>
      <span className="reel-story-category">{article.category ?? "Technology"}</span>
      <span className="reel-story-title">{article.title}</span>
      <span className="reel-story-source">{article.source}</span>
    </>;
  }

  return (
    <section className="news-reel" aria-label="Rolling news reel" data-moving={moving}>
      <div className="reel-heading" title={sourceActive ? "Source refresh in progress" : "Latest indexed news"}>
        <span className={`reel-status-dot ${sourceActive ? "active" : ""}`} aria-hidden="true"/>
        <span>News wire</span>
      </div>
      <div className="reel-viewport" ref={rail}
        tabIndex={0} role="group" aria-label="Newest indexed headlines; scroll to browse"
        onPointerEnter={event => { if (event.pointerType === "mouse") setHovered(true); }}
        onPointerLeave={() => setHovered(false)}
        onPointerDown={event => { if (event.pointerType === "touch") onPlayingChange(false); }}
        onWheel={() => onPlayingChange(false)}
        onFocusCapture={() => setFocused(true)}
        onBlurCapture={event => {
          if (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget)) setFocused(false);
        }}>
        <div className="reel-track">
          <div className="reel-group" ref={primary}>
            {stories.map(article => (
              <button type="button" className="reel-story" key={article.id}
                title={article.title}
                aria-label={`Open news reel story: ${article.title}`} onClick={() => onOpen(article)}>
                {storyLabel(article)}
              </button>
            ))}
          </div>
          {overflow && !reduce && <div className="reel-group reel-repeat" aria-hidden="true">
            {stories.map(article => (
              <button type="button" className="reel-story" key={article.id}
                tabIndex={-1} onMouseDown={event => event.preventDefault()} onClick={() => onOpen(article)}>
                {storyLabel(article)}
              </button>
            ))}
          </div>}
        </div>
      </div>
      {!reduce && <button className="reel-toggle" type="button"
        aria-label={playing ? "Pause news reel" : "Play news reel"}
        title={playing ? "Pause headlines and artwork" : "Play headlines and artwork"}
        onClick={() => onPlayingChange(!playing)}>
        <span aria-hidden="true">{playing ? "Ⅱ" : "▷"}</span>
      </button>}
    </section>
  );
}
