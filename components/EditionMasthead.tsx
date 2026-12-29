import type { Article, NewsHealth } from "../lib/api";
import { timestamp } from "../lib/dates";
import EditionActivity from "./EditionActivity";
import Ink from "./Ink";

export default function EditionMasthead({ articles, lastChecked, newsHealth, newStoryCount, refreshError, sample: sampleMode, explore }: {
  articles: Article[]; lastChecked: Date | null; newsHealth: NewsHealth | null;
  newStoryCount: number; refreshError: string; sample: boolean; explore: () => void;
}) {
  return (
    <div className="editorial-masthead">
      <div className="masthead-main">
        <div className="edition-byline">
          <div className="edition-date">{sampleMode && <><b>Sample edition</b> · </>}{lastChecked ? lastChecked.toLocaleDateString("en-GB", sampleMode ? { day: "numeric", month: "short" } : { weekday: "long", day: "numeric", month: "long", year: "numeric" }) : "Technology news"}</div>
          {lastChecked && (
            <details onBlur={event => {
              if (!event.currentTarget.contains(event.relatedTarget)) event.currentTarget.open = false;
            }} onKeyDown={event => {
              if (event.key === "Escape") event.currentTarget.open = false;
            }} className="edition-status" data-alert={!!refreshError || ["error", "degraded"].includes(newsHealth?.worker_status ?? "")}>
              <summary><Ink name="clock" size={14} />{refreshError ? "Refresh failed" : ["error", "degraded"].includes(newsHealth?.worker_status ?? "") ? "Refresh incomplete" : newsHealth?.worker_status === "running" ? "Refreshing sources" : "Checked " + lastChecked.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                {newStoryCount > 0 && <b>+{newStoryCount} new</b>}<Ink name="right" size={12}/></summary>
              <p className="feed-freshness" role="status" data-worker={newsHealth?.worker_status ?? "unknown"}>
              <span className="feed-freshness-dot" aria-hidden="true" />
              Indexed feed checked at {lastChecked.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}.
              {newsHealth?.worker_status === "running" ? " Source refresh in progress." : ""}
              {newsHealth?.worker_status === "not_started" || newsHealth?.worker_status === "not_configured"
                ? " Automatic source refresh is not running." : ""}
              {newsHealth?.worker_status === "degraded" || newsHealth?.worker_status === "error"
                ? " The last source refresh did not fully complete." : ""}
              {newsHealth?.last_successful_cycle_at && timestamp(newsHealth.last_successful_cycle_at)
                ? ` Last successful source refresh: ${new Date(newsHealth.last_successful_cycle_at).toLocaleString()}.` : ""}
              {articles.length > 0 && !timestamp(articles[0].published_at)
                ? " Latest publication time unavailable."
                : articles.length > 0 && timestamp(articles[0].published_at) < lastChecked.getTime() - 86400000
                ? " Latest indexed news is over 24 hours old." : ""}
              {newStoryCount > 0 ? ` ${newStoryCount} stories newly appearing in the feed.` : ""}
              {refreshError ? ` ${refreshError}` : ""}
              </p>
            </details>
          )}
        </div>
        <h1>Daily <span>Briefing</span></h1>
      </div>
      {lastChecked && articles.length > 0 && <EditionActivity reference={lastChecked} articles={articles} explore={explore} />}
    </div>
  );
}
