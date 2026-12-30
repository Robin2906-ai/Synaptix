import { useMemo, useState } from "react";
import type { Article, WireItem } from "../lib/api";
import { formatDate, relativeDate } from "../lib/dates";
import { newsstand } from "../lib/frontPage";

const FIRST_STANDS = 12;
const HEADLINES = 4;

/** The latest headlines of every publisher. Stories with a briefing open here, the rest at the publisher. */
export default function Newsstand({ wire, articles, reference, open }: {
  wire: WireItem[]; articles: Article[]; reference: Date | null; open: (article: Article) => void;
}) {
  const [all, setAll] = useState(false);
  const stands = useMemo(() => newsstand(wire), [wire]);
  const briefings = useMemo(() => new Map(articles.map(article => [article.url, article])), [articles]);
  const shown = all ? stands : stands.slice(0, FIRST_STANDS);
  const count = stands.reduce((sum, stand) => sum + Math.min(HEADLINES, stand.headlines.length), 0);
  if (stands.length < 2) return null;
  return <section className="newsstand" aria-labelledby="newsstand-title">
    <div className="newsstand-heading">
      <h2 id="newsstand-title">Newsstand</h2>
      <p>{count} fresh headlines from {stands.length} publishers</p>
    </div>
    <div className="newsstand-grid" id="newsstand-list">
      {shown.map(({ publisher, headlines }) => <div className="stand" key={publisher}>
        <h3>{publisher}</h3>
        <ul>{headlines.slice(0, HEADLINES).map(item => {
          const briefing = briefings.get(item.url);
          const date = <time dateTime={item.published_at ?? undefined} title={formatDate(item.published_at)}>{relativeDate(item.published_at, reference)}</time>;
          return <li key={item.url}>
            {briefing
              ? <button type="button" onClick={() => open(briefing)}>{item.title}</button>
              : <a href={item.url} target="_blank" rel="noopener noreferrer">{item.title}<span className="sr-only"> (opens {publisher} in a new tab)</span></a>}
            {date}
          </li>;
        })}</ul>
      </div>)}
    </div>
    {stands.length > FIRST_STANDS && <button type="button" className="poster-line newsstand-more" aria-expanded={all} aria-controls="newsstand-list"
      onClick={() => setAll(!all)}>{all ? "Show fewer publishers" : `Show all ${stands.length} publishers`}</button>}
  </section>;
}
