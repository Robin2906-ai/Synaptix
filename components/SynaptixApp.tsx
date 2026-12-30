
"use client";

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { publisherHeadlines, type WireItem } from "../lib/api";
import Ink, { Logomark } from "./Ink";
import CompanyIndex from "./CompanyIndex";
import ArticlePreview from "./ArticlePreview";
import ArticleReader from "./ArticleReader";
import AssistantView from "./AssistantView";
import CoveragePanels from "./CoveragePanels";
import EditionMasthead from "./EditionMasthead";
import HeadlineRail from "./HeadlineRail";
import SiteFooter from "./SiteFooter";
import { StoryPrints } from "./StoryArt";
import BackToTop from "./BackToTop";
import StoryCard from "./StoryCard";
import { useAssistant } from "./useAssistant";
import { relativeDate, timestamp } from "../lib/dates";
import { leadStories, mixPublishers } from "../lib/frontPage";
import { assignPrints } from "../lib/storyPrints";
import { onBackForward } from "../lib/backForward";
import { viewFrom, viewPath } from "../lib/view";
import { SITE_TITLE, storyIdFrom, storyPath } from "../lib/site";
import ThemeControl from "./ThemeControl";
import NewsReel from "./NewsReel";
import PosterFront from "./PosterFront";
import QuickEdition from "./QuickEdition";
import ReadAloud from "./ReadAloud";
import { topicStyle } from "../lib/posters";
import { closeWithPicture, openWithPicture } from "../lib/storyTransition";
import { FeedSkeleton, GlideTabs, MagneticButton } from "./MotionControls";
import {
  getArticles,
  getNewsHealth,
  type NewsHealth,
  getArticle,
  searchNews,
  type NewsSearchRequest,
  type Article,
  sampleMode,
} from "../lib/edition";

const bookmarkKey = sampleMode ? "synaptix-demo-bookmarks" : "synaptix-bookmarks";

/** Stories shown at first and added by "Load more". */
const PAGE_STORIES = 24;

const navigation = [
  { label: "Home", icon: "home" },
  { label: "Explore", icon: "explore" },
  { label: "Companies", icon: "company" },
  { label: "AI Assistant", icon: "ai" },
  { label: "Saved", icon: "heart" },
] as const;

export default function SynaptixApp({ initialArticle = null }: { initialArticle?: Article | null }) {
  const searchInput = useRef<HTMLInputElement>(null);
  const searchPanel = useRef<HTMLElement>(null);

  function previewResult(article: Article) {
    setSearchPreview(article);
    // Wait until the updated details element has mounted, including after a
    // previously collapsed preview. Do not steal focus while typing a query.
    requestAnimationFrame(() => {
      const rail = searchPanel.current;
      if (!rail) return;
      const preview = rail.querySelector("details");
      if (preview) preview.open = true;
      rail.scrollTop = 0;
      if (window.matchMedia("(max-width: 1050px)").matches) {
        preview?.querySelector("summary")?.focus({ preventScroll: true });
        rail.scrollIntoView({ block: "start", behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
      }
    });
  }
  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if (event.defaultPrevented || event.isComposing || event.altKey) return;
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        searchInput.current?.focus();
        searchInput.current?.select();
        return;
      }
      if (event.metaKey || event.ctrlKey) return;
      if (event.target instanceof HTMLElement && (event.target.isContentEditable || event.target.matches("input,textarea,select"))) return;
      if (event.key === "/") {
        event.preventDefault();
        searchInput.current?.focus();
      }
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);
  const [articles, setArticles] = useState<Article[]>([]);
  const assistant = useAssistant(articles);
  const [activeNav, setActiveNav] = useState("Home");
  const [category, setCategory] = useState("All");
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState<"latest" | "impact">("latest");
  const [quickEdition, setQuickEdition] = useState<Article[] | null>(null);
  const [motionPlaying, setMotionPlaying] = useState(true);
  const [selected, setSelected] = useState<Article | null>(initialArticle);
  const selectedId = useRef<number | null>(initialArticle?.id ?? null);
  const motionRef = useRef(true);
  const articlesRef = useRef<Article[]>([]);
  const [saved, setSaved] = useState<number[]>([]);
  const [company, setCompany] = useState("");
  const [visibleCount, setVisibleCount] = useState(PAGE_STORIES);
  // The front page already leads with posters, so its list starts shorter.
  const shownCount = visibleCount - (activeNav === "Home" ? 6 : 0);
  const [remoteResults, setRemoteResults] = useState<{ key: string; articles: Article[]; hasMore: boolean; nextOffset: number; error?: string } | null>(null);
  const lastTyped = useRef(0);
  const remoteRequest = useRef<AbortController | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [searchRevision, setSearchRevision] = useState(0);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [wire, setWire] = useState<WireItem[]>([]);
  const wireRequest = useRef<AbortController | null>(null);
  const [searchPreview, setSearchPreview] = useState<Article | null>(null);
  const [lastChecked, setLastChecked] = useState<Date | null>(null);
  const [newsHealth, setNewsHealth] = useState<NewsHealth | null>(null);
  const healthRequest = useRef<AbortController | null>(null);
  const [refreshError, setRefreshError] = useState("");
  const loadingRef = useRef(false);
  const indexedIds = useRef<Set<number> | null>(null);
  const [newStoryCount, setNewStoryCount] = useState(0);

  const loadNews = useCallback(async (silent = false) => {
    if (loadingRef.current) return;
    loadingRef.current = true;
    if (!sampleMode) {
      wireRequest.current?.abort();
      const request = new AbortController();
      wireRequest.current = request;
      void publisherHeadlines(request.signal).catch(() => []).then(items => {
        if (!request.signal.aborted) setWire(items);
      });
    }
    if (!silent) {
      setLoading(true);
      setError("");
    }
    try {
      const result = await getArticles(200);
      const latestArticles = result.articles ?? [];
      if (indexedIds.current) {
        const previous = indexedIds.current;
        setNewStoryCount(latestArticles.filter(article => !previous.has(article.id)).length);
      }
      indexedIds.current = new Set(latestArticles.map(article => article.id));
      setArticles(latestArticles);
      setLastChecked(new Date());
      healthRequest.current?.abort();
      const controller = new AbortController();
      healthRequest.current = controller;
      // This separate, nonblocking check distinguishes indexed-feed polling
      // from actual scheduled source collection.
      void getNewsHealth(controller.signal).then((status) => {
        if (!controller.signal.aborted) setNewsHealth(status);
      }).catch(() => {
        if (!controller.signal.aborted) setNewsHealth(null);
      });
      setRefreshError("");
      setError("");
    } catch {
      if (silent) setRefreshError("Feed refresh failed. Showing previously loaded stories.");
      else setError("Unable to connect to the Synaptix backend.");
    } finally {
      loadingRef.current = false;
      setLoading(false);
    }
  }, [setLoading, setError, setArticles, setWire]);

  useEffect(() => {
    selectedId.current = selected?.id ?? null;
    articlesRef.current = articles;
    motionRef.current = motionPlaying;
  }, [selected, articles, motionPlaying]);

  useEffect(() => {
    document.title = selected ? `${selected.title} — Synaptix` : SITE_TITLE;
  }, [selected]);

  const listPath = viewPath({ page: activeNav, topic: category, company });
  const listPathRef = useRef(listPath);
  // Set while the address leads, so that it is not overwritten before it is read.
  const addressLeads = useRef(true);
  /** Where the reader was in a list when they opened a story from it. */
  const listPlace = useRef<{ path: string; y: number } | null>(null);
  useEffect(() => { listPathRef.current = listPath; }, [listPath]);

  // Every page and story has its own address, so reload, Back and shared links work.
  const address = selected ? storyPath(selected.id) : listPath;
  useEffect(() => {
    if (addressLeads.current || window.location.pathname + window.location.search === address) return;
    window.history.pushState(null, "", address);
  }, [address]);

  // Return to the same place in the list after reading a story.
  useLayoutEffect(() => {
    const place = listPlace.current;
    if (selected || !place) return;
    if (place.path === listPathRef.current) window.scrollTo({ top: place.y, behavior: "instant" });
  }, [selected]);

  // The browser would restore a position before the list is back on the page, so
  // positions are handled here. A reload is still left to the browser.
  useEffect(() => {
    const manual = () => { window.history.scrollRestoration = "manual"; };
    const automatic = () => { window.history.scrollRestoration = "auto"; };
    manual();
    window.addEventListener("pageshow", manual);
    window.addEventListener("pagehide", automatic);
    return () => {
      automatic();
      window.removeEventListener("pageshow", manual);
      window.removeEventListener("pagehide", automatic);
    };
  }, []);

  // False the moment another page replaces this one. Ordinary effects are cleaned
  // up a little later, and a quick Back press in between belongs to the router.
  const onScreen = useRef(false);
  useLayoutEffect(() => {
    onScreen.current = true;
    return () => { onScreen.current = false; };
  }, []);

  // Show what the address names: on arrival, and after Back or Forward. This must
  // come after the effect that writes the address, which would otherwise run late
  // and add a false history entry.
  useEffect(() => {
    let request: AbortController | undefined;
    // What the Next.js router keeps in each history entry for the page it rendered.
    const routerState: unknown = window.history.state;
    async function follow(event?: PopStateEvent) {
      const ours = window.location.pathname === "/" || storyIdFrom(window.location.pathname) !== null;
      if (event) {
        if (!ours || !onScreen.current) return;
        // This component shows all of these addresses. Left to itself, the router
        // may fetch the page again and jump to the top while someone is reading.
        event.stopImmediatePropagation();
        if (routerState) window.history.replaceState(routerState, "", window.location.href);
      }
      const show = (article: Article) => {
        setSelected(article);
        if (event) window.scrollTo({ top: 0, behavior: "instant" });
      };
      request?.abort();
      addressLeads.current = false;
      const id = storyIdFrom(window.location.pathname);
      if (id === null) {
        const view = viewFrom(window.location.search);
        const path = viewPath(view);
        if (window.location.search && window.location.pathname + window.location.search !== path) window.history.replaceState(null, "", path);
        // Returning to the list a story was opened from keeps its search and length.
        if (path === listPathRef.current) {
          const closing = selectedId.current;
          // Some browsers already animate a swipe back.
          const animate = !!event && closing !== null && motionRef.current && !("hasUAVisualTransition" in event && event.hasUAVisualTransition);
          closeWithPicture(closing ?? 0, animate, () => {
            // Forward may have been pressed before the animation began.
            if (storyIdFrom(window.location.pathname) === null) setSelected(null);
          });
          return;
        }
        setSelected(null);
        listPlace.current = null;
        if (event) window.scrollTo({ top: 0, behavior: "instant" });
        setActiveNav(view.page);
        setCategory(view.topic);
        setCompany(view.company);
        setSearch("");
        setSearchPreview(null);
        setVisibleCount(PAGE_STORIES);
        return;
      }
      if (id === selectedId.current) return;
      const loaded = articlesRef.current.find(article => article.id === id);
      if (loaded) { show(loaded); return; }
      addressLeads.current = true;
      const controller = request = new AbortController();
      try {
        const article = await getArticle(id, controller.signal);
        if (controller.signal.aborted) return;
        show(article);
      } catch {
        if (controller.signal.aborted) return;
        setSelected(null);
        window.history.replaceState(null, "", listPathRef.current);
      }
      addressLeads.current = false;
    }
    const initial = window.setTimeout(() => void follow(), 0);
    const stop = onBackForward(event => void follow(event));
    return () => {
      window.clearTimeout(initial);
      stop();
      request?.abort();
    };
  }, []);

  useEffect(() => {
    const initialLoad = window.setTimeout(() => {
      void loadNews();
      try {
        setMotionPlaying(localStorage.getItem("synaptix-wire") !== "off");
        const stored = JSON.parse(localStorage.getItem(bookmarkKey) ?? "[]");
        if (Array.isArray(stored)) setSaved(stored.filter((id) => typeof id === "number"));
      } catch {
        // Ignore unavailable or invalid local storage.
      }
    }, 0);
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") void loadNews(true);
    }, 60_000);

    return () => {
      window.clearTimeout(initialLoad);
      window.clearInterval(timer);
      healthRequest.current?.abort();
      wireRequest.current?.abort();
    };
  }, [loadNews]);

  const categories = useMemo(
    () => [
      "All",
      ...Array.from(
        new Set(
          articles
            .map((a) => a.category)
            .filter((c): c is string => Boolean(c))
        )
      ),
    ],
    [articles]
  );

  const companies = useMemo(() => {
    const counts: Record<string, number> = {};

    articles.forEach((article) => {
      new Set(article.companies).forEach((name) => {
        counts[name] = (counts[name] ?? 0) + 1;
      });
    });

    return Object.entries(counts).sort((a, b) => b[1] - a[1]);
  }, [articles]);

  const topics = useMemo(() => {
    const counts: Record<string, number> = {};

    articles.forEach((article) => {
      if (article.category) {
        counts[article.category] =
          (counts[article.category] ?? 0) + 1;
      }
    });

    return Object.entries(counts).sort((a, b) => b[1] - a[1]);
  }, [articles]);

  const remoteKey = activeNav === "Explore" || activeNav === "Saved"
    ? JSON.stringify({
        query: search.trim(), company, category, sort,
        ...(activeNav === "Saved" ? {ids: saved.slice(0, 200)} : {}),
      } satisfies NewsSearchRequest)
    : "";
  const currentRemote = remoteKey && remoteResults?.key === remoteKey ? remoteResults : null;
  const remotePending = !!remoteKey && !currentRemote;
  const remoteError = currentRemote?.error;

  useEffect(() => {
    if (!remoteKey) return;
    const controller = new AbortController();
    remoteRequest.current?.abort();
    remoteRequest.current = controller;
    // Debounce typing; no paid AI calls are involved.
    const timer = window.setTimeout(async () => {
      setLoadingMore(false);
      try {
        const result = await searchNews({ ...JSON.parse(remoteKey), limit: 50, offset: 0 }, controller.signal);
        if (!controller.signal.aborted) setRemoteResults({key: remoteKey, articles: result.articles, hasMore: result.has_more, nextOffset: result.articles.length});
      } catch {
        if (!controller.signal.aborted) setRemoteResults({key: remoteKey, articles: [], hasMore: false, nextOffset: 0, error: "News search unavailable. Please retry."});
      }
    }, Math.max(0, lastTyped.current + 145 - performance.now()));
    return () => {
      window.clearTimeout(timer);
      controller.abort();
      remoteRequest.current?.abort();
    };
  }, [remoteKey, searchRevision]);

  const filtered = useMemo(() => {
    if (remoteKey) return currentRemote?.articles ?? [];
    return articles.filter((article) => category === "All" || article.category === category)
      .sort((a, b) => sort === "impact"
        ? b.importance - a.importance || timestamp(b.published_at) - timestamp(a.published_at)
        : timestamp(b.published_at) - timestamp(a.published_at));
  }, [articles, category, sort, remoteKey, currentRemote]);

  async function loadMoreStories() {
    if (feed.length > shownCount) {
      setVisibleCount((n) => n + PAGE_STORIES);
      return;
    }
    if (!currentRemote?.hasMore || loadingMore || !remoteKey) return;
    const controller = new AbortController();
    remoteRequest.current?.abort();
    remoteRequest.current = controller;
    setLoadingMore(true);
    try {
      const result = await searchNews({ ...JSON.parse(remoteKey), limit: 50, offset: currentRemote.nextOffset }, controller.signal);
      if (controller.signal.aborted) return;
      setRemoteResults((old) => old?.key === remoteKey ? {
        key: remoteKey,
        articles: Array.from(new Map([...old.articles, ...result.articles].map(a => [a.id, a])).values()),
        hasMore: result.has_more && old.nextOffset + result.articles.length <= 10000,
        nextOffset: old.nextOffset + result.articles.length,
      } : old);
      setVisibleCount((n) => n + PAGE_STORIES);
    } catch {
      if (!controller.signal.aborted) setRemoteResults((old) => old?.key === remoteKey
        ? {...old, error: "Unable to load additional stories. Please retry."} : old);
    } finally {
      if (!controller.signal.aborted) setLoadingMore(false);
    }
  }

  const featuredCandidates = activeNav === "Home" && category === "All" && !search && !company
    ? sort === "impact" ? filtered.slice(0, 6) : leadStories(filtered)
    : [];
  // A cover and three more posters. The 60-second edition covers all six leads.
  const posters = featuredCandidates.slice(0, 4);
  const digest = featuredCandidates.map((item, i) =>
    `Story ${i + 1} from ${item.source} — ${item.title}. ${item.ai_summary ?? ""}`).join(" ");

  const filteredPreview = search.trim() && activeNav === "Explore"
    ? filtered.find((a) => a.id === searchPreview?.id) ?? filtered[0] ?? null
    : null;

  const rest = posters.length ? filtered.filter(a => !posters.some(poster => poster.id === a.id)) : filtered;
  // Search results and impact keep their exact order.
  const feed = sort === "latest" && !search.trim() && !company ? mixPublishers(rest) : rest;

  const prints = assignPrints([...featuredCandidates, ...feed, ...articles]);

  const directory = activeNav === "Companies";
  const companyStories = useMemo(() => articles.filter(a => a.companies.length > 0), [articles]);
  const suggestions = activeNav === "Saved" && saved.length === 0;
  const shortcuts = directory ? companyStories
    : suggestions || activeNav === "Home" ? articles : filtered;

  function navigate(label: string) {
    setActiveNav(label);
    setQuickEdition(null);
    setSearchPreview(null);
    listPlace.current = null;
    closeArticle();
    setCategory("All");
    setCompany("");
    setSearch("");
    setVisibleCount(PAGE_STORIES);
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  function toggleSaved(id: number) {
    const updated = saved.includes(id)
      ? saved.filter((value) => value !== id)
      : [...saved, id];

    setSaved(updated);

    try {
      localStorage.setItem(
        bookmarkKey,
        JSON.stringify(updated)
      );
    } catch {
      // Bookmarks remain available for this session.
    }
  }

  function openArticle(article: Article) {
    if (!selected) listPlace.current = { path: listPath, y: window.scrollY };
    openWithPicture(article.id, motionPlaying && !selected, () => {
      setQuickEdition(null);
      setSelected(article);
      window.scrollTo({ top: 0, behavior: "instant" });
    });
  }

  function closeArticle() {
    setSelected(null);
  }

  function goBack() {
    if (selected) closeWithPicture(selected.id, motionPlaying, closeArticle);
  }

  function openAI(article?: Article, excerpt = "", prompt = "") {
    navigate("AI Assistant");
    assistant.begin(article, excerpt, prompt);
  }

  const coveragePanels = <CoveragePanels topics={topics} companies={companies}
    onTopic={name => { navigate("Explore"); setCategory(name); }}
    onCompany={name => { navigate("Explore"); setCompany(name); }} />;

  const onFront = activeNav === "Home" && !selected;
  const showTicker = activeNav === "Home" && !selected && category === "All" && (wire.length > 0 || (!loading && !error && articles.length > 0));

  return (
    <StoryPrints value={prints}>
    <main id="edition-start" className={`synaptix-app ${showTicker ? "has-news-ticker" : ""}`}>
      <a className="skip-link" href="#content">Skip to the news</a>
      <section className="workspace">
        <header className="header magazine-header">
          <div className="magazine-header-inner">
            <button className="magazine-brand" onClick={() => navigate("Home")} aria-label="Synaptix home">
              <Logomark /><strong>Synaptix</strong>
            </button>
            <nav className="magazine-nav" aria-label="Main navigation">
              {navigation.filter(item => item.label !== "AI Assistant").map(item => <button key={item.label} aria-current={activeNav === item.label ? "page" : undefined}
                onClick={() => navigate(item.label)}>
                {item.label}
                {item.label === "Saved" && saved.length > 0 && <small>{saved.length}</small>}
              </button>)}
            </nav>
          <div className="global-search" data-filled={!!search.trim()}>
            <Ink name="search" size={17} />
            <input ref={searchInput} aria-keyshortcuts="/ Meta+k Control+k"
              placeholder="Search"
              onKeyDown={event => {
                if (event.key === "Escape") {
                  if (search) { setSearch(""); setSearchPreview(null); }
                  else event.currentTarget.blur();
                }
              }}
              value={search}
              maxLength={250}
              aria-label="Search news"
              onChange={(event) => {
                window.scrollTo({ top: 0, behavior: "instant" });
                setActiveNav("Explore");
                listPlace.current = null;
                closeArticle();
                setCompany("");
                setCategory("All");
                lastTyped.current = event.target.value.trim() ? performance.now() : 0;
                setSearch(event.target.value);
                setSearchPreview(null);
                setVisibleCount(PAGE_STORIES);
              }}
            />
            {search
              ? <button className="search-clear" aria-label="Clear search" onClick={() => {setSearch(""); setSearchPreview(null); searchInput.current?.focus();}}><Ink name="close" size={16}/></button>
              : <kbd aria-hidden="true">/</kbd>}
          </div>

          <button
            className="header-refresh motion-refresh"
            type="button" data-busy={loading} aria-busy={loading}
            title="Refresh news" aria-label={loading ? "Refreshing news" : "Refresh news"}
            onClick={() => void loadNews()}
            disabled={loading}
          >
            {loading ? <span className="progress-track" aria-hidden="true"><i /></span> : <Ink name="refresh" size={20} />}
          </button>

          <ThemeControl animate={motionPlaying} onAnimate={enabled => {
            setMotionPlaying(enabled);
            try { localStorage.setItem("synaptix-wire", enabled ? "on" : "off"); } catch { /* Session only */ }
          }} />
          <MagneticButton className="header-ask" aria-label="Ask Synaptix AI Assistant" onClick={() => openAI()}>
            <Ink name="ai" /> Ask Synaptix
          </MagneticButton>
          </div>
        </header>

        <div id="content" tabIndex={-1}>
        {onFront && !loading && !error && posters.length > 0 && <PosterFront stories={posters} motion={motionPlaying} saved={saved} sample={sampleMode}
          bookmark={toggleSaved} open={openArticle} ask={openAI} quick={() => setQuickEdition(featuredCandidates)}
          reference={article => relativeDate(article.published_at, lastChecked)} />}
        {onFront && loading && category === "All" && <div className="poster poster-cover poster-waiting" aria-hidden="true" />}
        {showTicker && <NewsReel wire={wire} articles={articles} sourceActive={newsHealth?.worker_status === "running"} onOpen={openArticle}
          playing={motionPlaying} />}
        <div className={`workspace-content ${selected ? "story-page" : activeNav === "AI Assistant" ? "" :
          activeNav === "Home" ? "wide-edition editorial-home" : "wide-edition archive-edition"}`}>
          {selected ? (
            <ArticleReader key={selected.id} article={selected} articles={articles} saved={saved.includes(selected.id)}
              backLabel={activeNav === "AI Assistant" ? "Back to chat" : "Back to feed"}
              onBack={goBack} onSave={() => toggleSaved(selected.id)} onAsk={openAI} onOpen={openArticle}
              onCompany={name => { navigate("Explore"); setCompany(name); }} />
          ) : activeNav === "AI Assistant" ? (
            <AssistantView assistant={assistant} onRead={openArticle} />
          ) : (
            <>
              {activeNav === "Home" ? (
                <EditionMasthead articles={articles} lastChecked={lastChecked} newsHealth={newsHealth} newStoryCount={newStoryCount}
                  refreshError={refreshError} sample={sampleMode} explore={() => navigate("Explore")} />
              ) : <div className="page-heading">
                <div className="heading-copy"><h1>{activeNav}</h1><p>{activeNav === "Saved" ? "Your personal reading collection." : activeNav === "Companies" ? "Track the companies and organizations behind the news." : "Explore the world of technology."}</p></div>

              </div>}

              {activeNav !== "Home" && refreshError && <p className="feed-freshness" role="status">{refreshError}</p>}
              {loading ? (
                <FeedSkeleton featured={activeNav === "Home"} />
              ) : error ? (
                <div className="empty-state">
                  <p>{error}</p>
                  <button className="primary-button" onClick={() => void loadNews()}>
                    Retry
                  </button>
                </div>
              ) : (
                <>
                  {!directory && <>
                    <div className="filter-bar" style={category === "All" ? undefined : topicStyle(category)}>
                      <GlideTabs categories={categories} active={category} onChange={(name) => {
                        setCategory(name);
                        // The posters come and go with "All", so start again from the top.
                        if (activeNav === "Home") window.scrollTo({ top: 0, behavior: "instant" });
                        setVisibleCount(PAGE_STORIES);
                      }} />

                      <select
                        value={sort}
                        onChange={(event) => {
                          setSort(event.target.value === "impact" ? "impact" : "latest");
                          setVisibleCount(PAGE_STORIES);
                        }}
                        aria-label="Sort articles"
                      >
                        <option value="latest">Latest first</option>
                        <option value="impact">Highest impact</option>
                      </select>
                    </div>

                    {company && (
                      <div className="context-bar">
                        <span>Company: {company}</span>
                        <button aria-label={`Stop filtering by ${company}`} onClick={() => setCompany("")}>×</button>
                      </div>
                    )}
                  </>}
                  {activeNav === "Home" && (
                    <section aria-label="Ask about the news" className="daily-insights">
                      <div className="research-panel">
                        <form onSubmit={event => {
                          event.preventDefault();
                          const prompt = String(new FormData(event.currentTarget).get("research") ?? "").trim();
                          if (prompt) openAI(undefined, "", prompt);
                        }}>
                          <Ink name="ai" size={18} />
                          <input aria-label="Ask about these stories" placeholder="Ask about these stories…"
                            name="research" required maxLength={5000} />
                          <button type="submit" aria-label="Open research assistant"><Ink name="up" /></button>
                        </form>
                      </div>
                      {digest && <ReadAloud digest text={digest} />}
                    </section>
                  )}
                  <div className={`dashboard${activeNav === "Home" ? " front-feed" : ""}${filteredPreview ? " search-results" : ""}${directory ? " directory" : ""}`}>
                    {activeNav !== "Home" && (
                      <HeadlineRail
                        articles={shortcuts}
                        pending={remotePending}
                        heading={directory ? "Company news" : suggestions ? "Discover" :
                          activeNav === "Saved" ? "Reading list" : "Headlines"}
                        reference={lastChecked}
                        open={filteredPreview ? previewResult : openArticle}
                      />
                    )}
                    {directory ? (
                      <CompanyIndex open={openArticle} companies={companies} articles={articles} sample={sampleMode}
                        reference={article => relativeDate(article.published_at, lastChecked)}
                        onSelect={name => { navigate("Explore"); setCompany(name); }} />
                    ) : (
                      <section className="feed">

                        {(!posters.length || feed.length > 0) && <div className="section-heading">
                          <h2>
                            {activeNav === "Saved"
                              ? "Saved stories"
                              : search.trim() ? "Search results" : "Latest developments"}
                          </h2>
                          <span>{feed.length}{currentRemote?.hasMore ? "+" : ""} {feed.length === 1 && !currentRemote?.hasMore ? "STORY" : "STORIES"}</span>
                        </div>}

                        <div className={`news-grid ${activeNav === "Home" ? "editorial-feed" : ""}`} aria-busy={remotePending}>
                          {feed.slice(0, shownCount).map((article) => (
                            <StoryCard key={article.id} article={article} reference={lastChecked} bookmarked={saved.includes(article.id)}
                              previewed={filteredPreview ? filteredPreview.id === article.id : undefined}
                              onBookmark={() => toggleSaved(article.id)}
                              onHeadline={() => {
                                if (filteredPreview) previewResult(article);
                                else openArticle(article);
                              }}
                              onOpen={() => openArticle(article)} onAsk={() => openAI(article)}
                              onCompany={(name) => { navigate("Explore"); setCompany(name); }} />
                          ))}
                        </div>

                        {remotePending ? <FeedSkeleton searching />
                          : remoteError && <div className="empty-state" role="status">
                            <p>{remoteError}</p>
                            <button className="secondary-button" onClick={() => {
                              setRemoteResults(null); setSearchRevision((n) => n + 1);
                            }}>Retry search</button>
                          </div>}
                        {!remotePending && !remoteError && filtered.length === 0 && (
                          suggestions ? (
                            <div className="empty-state saved-start">
                              <Ink name="heart" size={30} />
                              <h3>Save stories for later</h3>
                              <p>Select the heart on a story to keep it here on this device.</p>
                              <button type="button" className="primary-button" onClick={() => navigate("Explore")}>
                                Explore stories <Ink name="arrow" size={16} />
                              </button>
                            </div>
                          ) : <div className="empty-state">
                              <h3>No stories found{search.trim() ? ` for “${search.trim()}”` : ""}</h3>
                              <p>{search.trim() ? "Check the spelling or try fewer words. You can also ask the assistant." : "Try another topic or company."}</p>
                              <div className="empty-actions">
                                {search.trim() && <button type="button" className="primary-button" onClick={() => openAI(undefined, "", search.trim())}>
                                  <Ink name="ai" size={16} /> Ask AI</button>}
                                <button type="button" className="secondary-button" onClick={() => { setSearch(""); setCategory("All"); setCompany(""); }}>
                                  Show all stories</button>
                              </div>
                            </div>
                        )}
                        {activeNav === "Saved" && saved.length > 200 && <p className="muted">Showing the first 200 saved IDs.</p>}
                        {(feed.length > shownCount || currentRemote?.hasMore) && !remotePending && (
                          <button className="load-more" disabled={loadingMore}
                            onClick={() => void loadMoreStories()}>
                            {loadingMore ? "Loading…" : "Load more stories ↓"}
                          </button>
                        )}
                      </section>
                    )}

                    {activeNav !== "Home" && <aside ref={searchPanel} id={filteredPreview ? "search-preview" : undefined}
                      aria-label={filteredPreview ? "Search preview" : "Related coverage"}
                      className={`right-rail ${filteredPreview ? "has-search-preview" : ""}`}>
                      {company && activeNav === "Explore" && <section className="rail-card">
                        <div className="section-heading"><h2>{company}</h2></div>
                        <p className="muted">Technology coverage in the indexed articles.</p>
                        <div className="card-tags">{Array.from(new Set(filtered.flatMap(a => a.technologies))).slice(0, 10).map(tag => <span key={tag}>{tag}</span>)}</div>
                        <button className="secondary-button" onClick={() => {
                          const name = company;
                          openAI(undefined, "", `Explain what ${name} does, its main technologies, and why its recent developments matter for a beginner. Cite your sources.`);
                        }}>Ask for company background</button>
                      </section>}
                      {filteredPreview && (
                        <ArticlePreview key={filteredPreview.id} article={filteredPreview}
                          onRead={() => openArticle(filteredPreview)}
                          onAsk={() => openAI(filteredPreview)} />
                      )}
                      {coveragePanels}

                      <section className="rail-card ai-promo">
                        <span className="eyebrow">✳ SYNAPTIX AI</span>
                        <h2>Go beyond the headlines.</h2>
                        <p>
                          Ask questions and explore the context behind
                          technology developments.
                        </p>
                        <button onClick={() => openAI()}>
                          Start researching ↗
                        </button>
                      </section>
                    </aside>}
                  </div>
                </>
              )}
            </>
          )}
        </div>
        </div>
        <SiteFooter />
      </section>

      {quickEdition && <QuickEdition stories={quickEdition} motion={motionPlaying} close={() => setQuickEdition(null)}
        open={openArticle} ask={() => openAI(undefined, "", "What are the most important technology stories today?")} />}
      {(selected || activeNav !== "AI Assistant") && <BackToTop />}
      <nav className="mobile-nav">
        {navigation.map((item) => (
          <button
            key={item.label}
            aria-current={activeNav === item.label ? "page" : undefined}
            aria-label={item.label}
            className={activeNav === item.label ? "active" : ""}
            onClick={() => item.label === "AI Assistant" ? openAI() : navigate(item.label)}
          >
            <Ink name={item.icon} size={21} />
            <small>{item.label === "AI Assistant" ? "Ask AI" : item.label}</small>
          </button>
        ))}
      </nav>
    </main>
    </StoryPrints>
  );
}
