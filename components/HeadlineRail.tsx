"use client";

import { useMemo, useState } from "react";
import type { Article } from "../lib/api";
import { formatDate, relativeDate, timestamp } from "../lib/dates";
import Ink from "./Ink";

export default function HeadlineRail({ articles, reference, open, heading = "Headlines", pending }: {
  heading?: string; pending?: boolean;
  articles: Article[]; reference: Date | null; open: (article: Article) => void;
}) {
  const [impact, setImpact] = useState(false);
  const headlines = useMemo(() => [...articles].sort((a, b) =>
    (impact ? b.importance - a.importance : 0) ||
    timestamp(b.published_at) - timestamp(a.published_at)
  ).slice(0, 5), [articles, impact]);

  return (
    <aside className="headline-rail" aria-label="Headline shortcuts">
      <h2><Ink name="layers" size={19} /> {heading}</h2>
      {headlines.length ? <>
        <div className="headline-order" role="group" aria-label="Headline order">
          <button type="button" aria-pressed={!impact} onClick={() => setImpact(false)}>Latest</button>
          <button type="button" aria-pressed={impact} onClick={() => setImpact(true)}>Impact</button>
        </div>
        <ol>
          {headlines.map(article => (
            <li key={article.id}>
              <button type="button" onClick={() => open(article)} title={article.title}>
                <span className="headline-meta">
                  <span>{article.source}</span>
                  {impact ? <b>{article.importance}/10</b> :
                    <time dateTime={article.published_at ?? undefined} title={formatDate(article.published_at)}>
                      {relativeDate(article.published_at, reference)}
                    </time>}
                </span>
                <strong>{article.title}</strong>
              </button>
            </li>
          ))}
        </ol>
      </> : <p className="muted">{pending ? "Loading headlines…" : "No headlines in this view."}</p>}
      <a href="#edition-start"><Ink name="up" size={15} /> Back to top</a>
    </aside>
  );
}
