import type { ReactNode } from "react";
import type { Article } from "../lib/api";
import { spreads, type StoryLayout } from "../lib/spreads";

/** Stories set like a newspaper page: a lead, two beside it and a row of briefs, then again. */
export default function FrontPage({ stories, busy, list, card }: {
  stories: Article[]; busy: boolean;
  /** Search results stay a plain list beside their preview. */
  list: boolean;
  card: (article: Article, layout?: StoryLayout) => ReactNode;
}) {
  if (list) return <div className="news-grid" aria-busy={busy}>{stories.map(article => card(article))}</div>;
  return <div className="front-page" aria-busy={busy}>
    {spreads(stories).map(({ lead, sides, briefs }) => <div className="spread" key={(lead ?? briefs[0]).id}>
      {lead && <div className="spread-top">
        {card(lead, "lead")}
        <div className="spread-sides">{sides.map(article => card(article, "side"))}</div>
      </div>}
      {briefs.length > 0 && <div className="spread-row" data-count={briefs.length}>{briefs.map(article => card(article, "brief"))}</div>}
    </div>)}
  </div>;
}
