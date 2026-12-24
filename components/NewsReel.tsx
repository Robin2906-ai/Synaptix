"use client";

import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import type { Article } from "../lib/api";

const MOTION = "(prefers-reduced-motion: reduce)";
const SPEED = 36; // pixels per second; independent of display refresh rate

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

/** A real, native-scroll headline reel. No duplicate tabbable stories, no network,
 *  and no fake progress or "live" status. Motion pauses off-screen by design. */
export default function NewsReel({ articles, sourceActive, onOpen }: {
  articles: Article[];
  sourceActive: boolean;
  onOpen: (article: Article) => void;
}) {
  const stories = useMemo(() => newestStories(articles), [articles]);
  const rail = useRef<HTMLDivElement>(null);
  const direction = useRef(1);
  const [playing, setPlaying] = useState(true);
  const [overflow, setOverflow] = useState(false);
  const [visible, setVisible] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const reduce = useSyncExternalStore(subscribeMotion, reducedMotion, serverMotion);
  const moving = playing && overflow && visible && !hovered && !focused && !reduce;

  useEffect(() => {
    const element = rail.current;
    if (!element) return;
    const measure = () => setOverflow(element.scrollWidth - element.clientWidth > 2);
    const frame = requestAnimationFrame(measure);
    const resize = new ResizeObserver(measure);
    resize.observe(element);
    if (element.firstElementChild) resize.observe(element.firstElementChild);
    const intersection = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting));
    intersection.observe(element);
    return () => {
      cancelAnimationFrame(frame);
      resize.disconnect();
      intersection.disconnect();
    };
  }, [stories]);

  useEffect(() => {
    const element = rail.current;
    if (!moving || !element) return;
    let frame = 0, last = 0, waitUntil = 0;
    let position = element.scrollLeft;
    function tick(now: number) {
      if (!element) return;
      const elapsed = last ? Math.min((now - last) / 1000, .05) : 0;
      last = now;
      // Do not advance while the page is in another tab.
      if (!document.hidden && now >= waitUntil) {
        const max = element.scrollWidth - element.clientWidth;
        if (max > 2) {
          // Native touch/trackpad/keyboard scrolling retains its real position.
          if (Math.abs(element.scrollLeft - position) > 2) position = element.scrollLeft;
          position = Math.max(0, Math.min(max, position + direction.current * SPEED * elapsed));
          element.scrollLeft = position;
          // Pan back in the other direction, avoiding inaccessible duplicated items.
          if (position >= max - .5 && direction.current > 0) {
            direction.current = -1;
            waitUntil = now + 1100;
          } else if (position <= .5 && direction.current < 0) {
            direction.current = 1;
            waitUntil = now + 1100;
          }
        }
      }
      frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [moving, stories]);

  if (!stories.length) return null;

  return (
    <section className="news-reel" aria-label="Rolling news reel" data-moving={moving}>
      <div className="reel-header">
        <div className="reel-heading">
          <span className="reel-icon" aria-hidden="true">▤</span>
          <div>
            <h2>News reel</h2>
            <p>{sourceActive ? <><span className="reel-status-dot" aria-hidden="true"/> Source worker active</> : "Latest indexed news"}</p>
          </div>
        </div>
        {overflow && !reduce && <button className="reel-toggle" type="button"
          aria-label={playing ? "Pause news reel" : "Play news reel"}
          onClick={() => setPlaying(value => !value)}>
          <span aria-hidden="true">{playing ? "Ⅱ" : "▷"}</span> {playing ? "Pause" : "Play"}
        </button>}
      </div>
      <div className="reel-frame">
        <div className="reel-perforations reel-perforations-top" aria-hidden="true"/>
        <div className="reel-viewport" ref={rail}
          tabIndex={0} role="group" aria-label="Newest headlines; scroll to browse"
          onPointerEnter={event => { if (event.pointerType === "mouse") setHovered(true); }}
          onPointerLeave={() => setHovered(false)}
          onPointerDown={event => { if (event.pointerType === "touch") setPlaying(false); }}
          onWheel={() => setPlaying(false)}
          onFocusCapture={() => setFocused(true)}
          onBlurCapture={event => {
            if (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget)) setFocused(false);
          }}>
          <div className="reel-track">
            {stories.map(article => (
              <button type="button" className="reel-story" key={article.id}
                aria-label={`Open news reel story: ${article.title}`} onClick={() => onOpen(article)}>
                <span className="reel-story-meta"><span>{article.category ?? "Technology"}</span><span className="reel-story-arrow" aria-hidden="true">↗</span></span>
                <strong>{article.title}</strong>
                <small>{article.source}</small>
              </button>
            ))}
          </div>
        </div>
        <div className="reel-perforations reel-perforations-bottom" aria-hidden="true"/>
      </div>
    </section>
  );
}
