"use client";

import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import type { Article, WireItem } from "../lib/api";
import { mixPublishers } from "../lib/frontPage";

const MOTION = "(prefers-reduced-motion: reduce)";
const SPEED = 42; // CSS pixels per second, independent of display refresh rate
const SLOW_SPEED = 12; // While the cursor is over the wire
const HEADLINES = 24;
type Story = Article | WireItem;

function subscribeMotion(listener: () => void) {
  const media = window.matchMedia(MOTION);
  media.addEventListener("change", listener);
  return () => media.removeEventListener("change", listener);
}
function reducedMotion() { return window.matchMedia(MOTION).matches; }
function serverMotion() { return false; }

// Sample and offline editions do not have canonical URLs.
function storyKey(story: Story) {
  return story.url || ("id" in story ? "edition-" + story.id : story.source + "/" + story.title);
}

function newestStories(articles: Story[]) {
  const seen = new Set<string>();
  const newest = [...articles].sort((a, b) =>
    (Date.parse(b.published_at ?? "") || 0) - (Date.parse(a.published_at ?? "") || 0));
  return mixPublishers(newest.filter(article => {
    const key = storyKey(article);
    if (!article.title.trim() || seen.has(key)) return false;
    seen.add(key);
    return true;
  })).slice(0, HEADLINES);
}

/** Use direct headlines first, then fall back to indexed articles.
 * The duplicate is visual-only to make the scroll seamless; only the primary
 * group is keyboard/screen-reader accessible. */
export default function NewsReel({ articles, wire, sourceActive, onOpen, playing }: {
  articles: Article[];
  wire: WireItem[];
  sourceActive: boolean;
  onOpen: (article: Article) => void;
  playing: boolean;
}) {
  const refreshed = useMemo(() => newestStories(wire.length ? wire : articles), [articles, wire]);
  const [held, setHeld] = useState<Story[] | null>(null);
  const stories = held ?? refreshed;
  const rail = useRef<HTMLDivElement>(null);
  const track = useRef<HTMLDivElement>(null);
  const primary = useRef<HTMLDivElement>(null);
  const [overflow, setOverflow] = useState(false);

  const [focused, setFocused] = useState(false);
  const reduce = useSyncExternalStore(subscribeMotion, reducedMotion, serverMotion);
  const cycle = useRef(0);

  const touching = useRef(false);
  const resumeAfter = useRef(0);
  const moving = playing && overflow && !focused && !reduce;
  const pace = useRef(SPEED);
  useEffect(() => { pace.current = held ? SLOW_SPEED : SPEED; }, [held]);

  function openStory(story: Story) {
    const indexed = "id" in story ? story : articles.find(item => item.url === story.url);
    if (indexed) onOpen(indexed);
    else if (story.url.startsWith("https://")) window.open(story.url, "_blank", "noopener,noreferrer");
  }
  function release() {
    touching.current = false;
    resumeAfter.current = performance.now() + 1400;
  }

  useEffect(() => {
    const element = rail.current;
    const group = primary.current;
    if (!element || !group) return;
    const measure = () => {
      cycle.current = group.getBoundingClientRect().width;
      setOverflow(cycle.current > element.clientWidth + 2);
    };
    const frame = requestAnimationFrame(measure);
    const resize = new ResizeObserver(measure);
    resize.observe(element);
    resize.observe(group);
    return () => { cancelAnimationFrame(frame); resize.disconnect(); };
  }, [stories]);

  useEffect(() => {
    const element = rail.current;
    const strip = track.current;
    if (!element || !strip || !moving) return;
    let frame = 0, last = 0, speed = 0;
    let position = element.scrollLeft;
    function tick(now: number) {
      if (!element || !strip) return;
      const elapsed = last ? Math.min((now - last) / 1000, .05) : 0;
      last = now;
      // Preserve the fractional offset, including on low refresh-rate devices.
      // Let trackpads and touch momentum finish before taking control again.
      const offset = element.scrollLeft;
      if (touching.current || now < resumeAfter.current || document.hidden) {
        if (Math.abs(offset - position) > 1) resumeAfter.current = now + 1400;
        position = offset;
        speed = 0;
        strip.style.removeProperty("transform");
      } else if (cycle.current > 0) {
        if (Math.abs(offset - position) > 2) position = offset;
        speed += (pace.current - speed) * (1 - Math.exp(-elapsed / .26));
        position = (position + speed * elapsed) % cycle.current;
        // Native scrolling keeps touch, focus and wheel navigation intact.
        // Paint the fraction lost to scrollLeft rounding on the composited track.
        if (Math.abs(position - offset) >= 1) element.scrollLeft = position;
        strip.style.transform = `translate3d(${element.scrollLeft - position}px,0,0)`;
      }
      frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frame);
      strip.style.removeProperty("transform");
    };
  }, [moving, stories.length]);

  if (!stories.length) return null;

  function storyLabel(article: Story) {
    return <>
      <span className="reel-story-category">{"category" in article ? article.category ?? "Technology" : article.source}</span>
      <span className="reel-story-title">{article.title}</span>
      {"category" in article && <span className="reel-story-source">{article.source}</span>}
    </>;
  }

  return (
    <section className="news-reel" aria-label="Rolling news reel" data-moving={moving}
      data-pace={!moving ? "still" : held ? "slow" : "normal"}
      onPointerEnter={event => { if (event.pointerType === "mouse") setHeld(stories); }}
      onPointerLeave={() => setHeld(null)}>
      <div className="reel-heading" title={wire.length ? "Headlines directly from publisher feeds" : sourceActive ? "Source refresh in progress" : "Latest indexed news"}>
        <span className="wire-bars" aria-hidden="true"><i/><i/><i/><i/><i/></span>
        <span>{wire.length ? "Live wire" : "News wire"}</span>
      </div>
      <div className="reel-viewport" ref={rail}
        tabIndex={0} role="group" aria-label="Newest headlines; scroll to browse"
        onPointerDown={event => { if (event.pointerType !== "mouse") touching.current = true; }}
        onPointerUp={event => { if (event.pointerType !== "mouse") release(); }}
        onPointerCancel={release}
        onWheel={event => { if (event.deltaX || event.shiftKey) release(); }}
        onFocusCapture={event => setFocused(event.target.matches(":focus-visible"))}
        onBlurCapture={event => {
          if (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget)) setFocused(false);
        }}>
        <div className="reel-track" ref={track}>
          <div className="reel-group" ref={primary}>
            {stories.map(article => (
              <button type="button" className="reel-story" key={storyKey(article)}
                title={article.title}
                aria-label={`Open news reel story: ${article.title}`} onClick={() => openStory(article)}>
                {storyLabel(article)}
              </button>
            ))}
          </div>
          {playing && overflow && !reduce && <div className="reel-group reel-repeat" aria-hidden="true">
            {stories.map(article => (
              <button type="button" className="reel-story" key={storyKey(article)}
                tabIndex={-1} onMouseDown={event => event.preventDefault()} onClick={() => openStory(article)}>
                {storyLabel(article)}
              </button>
            ))}
          </div>}
        </div>
      </div>
    </section>
  );
}
