"use client";

import { useState } from "react";
import type { Article } from "../lib/api";

const hour = 3600000;
const clock = (ms: number) => new Date(ms).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

/** The sample is the currently loaded feed, not global publication volume. */
export default function EditionActivity({ articles, reference, explore }: {
  articles: Article[]; reference: Date; explore: () => void;
}) {
  const [bin, setBin] = useState<number | null>(null);
  const end = reference.getTime();
  const buckets = Array<number>(24).fill(0);
  for (const article of articles) {
    const age = end - Date.parse(article.published_at ?? "");
    if (age >= 0 && age < hour * 24) buckets[23 - Math.floor(age / hour)]++;
  }
  const sources = new Set(articles.map(a => a.source)).size;
  const max = Math.max(...buckets, 1);
  const start = end - (24 - (bin ?? 0)) * hour;
  const count = bin == null ? buckets.reduce((a,b) => a+b, 0) : buckets[bin];
  return <section className="edition-activity" aria-label="Indexed coverage">
    <button className="edition-totals" onClick={explore} aria-label={`${articles.length} loaded stories, explore coverage`}>
      <strong>{articles.length} {articles.length === 1 ? "story" : "stories"}</strong>
      <span>{sources} {sources === 1 ? "source" : "sources"}</span>
    </button>
    <div className="edition-trend">
      <div className="edition-bars" role="slider" aria-label="Publication activity in the loaded feed, last 24 hours"
        aria-valuemin={0} aria-valuemax={23} aria-valuenow={bin ?? 23}
        aria-valuetext={`${clock(start)} to ${clock(bin === null ? end : start + hour)}, ${count} stories`}
        tabIndex={0} onFocus={() => setBin(23)} onBlur={() => setBin(null)}
        onKeyDown={event => {
          const index = bin ?? 23;
          const values: Record<string, number> = { ArrowRight: index+1, ArrowUp: index+1, ArrowLeft: index-1, ArrowDown: index-1, Home: 0, End: 23 };
          if (Object.hasOwn(values, event.key)) {
            event.preventDefault();
            setBin(Math.max(0, Math.min(23, values[event.key])));
          }
          if (event.key === "Escape") event.currentTarget.blur();
        }}
        onPointerLeave={event => { if (!event.currentTarget.matches(":focus-visible")) setBin(null); }}>
        {buckets.map((value, i) => <span key={i} data-highlight={i === bin} data-empty={!value}
          onPointerEnter={() => setBin(i)} onClick={() => setBin(i)}>
          <i style={{ height: `${value ? 14 + 86 * value / max : 8}%` }} />
        </span>)}
      </div>
      <span>{bin === null ? `${count} in the last 24h` : `${clock(start)} · ${count} ${count === 1 ? "story" : "stories"}`}</span>
    </div>
  </section>;
}
