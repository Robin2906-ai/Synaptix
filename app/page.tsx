
"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { answerPacer } from "../lib/answerPacer";
import { CHAT_KEY, turnExpiry, fresh, readChat, saveChat, type Message } from "../lib/chatHistory";
import { publisherHeadlines, type WireItem } from "../lib/api";
import Ink, { Logomark } from "../components/Ink";
import EditionActivity from "../components/EditionActivity";
import AnswerMarkdown from "../components/AnswerMarkdown";
import ArticlePreview, { briefingText, safeLink } from "../components/ArticlePreview";
import ReadAloud from "../components/ReadAloud";
import ThemeControl from "../components/ThemeControl";
import NewsReel from "../components/NewsReel";
import { CoverageRow } from "../components/SignalAtlas";
import ArticleImage from "../components/ArticleImage";
import SpotlightDeck from "../components/SpotlightDeck";
import { FeedSkeleton, GlideTabs, HoldConfirmButton, LiquidHeart, MagneticButton } from "../components/MotionControls";
import {
  getArticles,
  getNewsHealth,
  type NewsHealth,
  getArticle,
  searchNews,
  type NewsSearchRequest,
  askTechAI,
  ChatRequestError,
  type Article,
  type SourceArticle,
  sampleMode,
} from "../lib/edition";

const bookmarkKey = sampleMode ? "synaptix-demo-bookmarks" : "synaptix-bookmarks";

const navigation = [
  { label: "Home", icon: "home" },
  { label: "Explore", icon: "explore" },
  { label: "Companies", icon: "company" },
  { label: "AI Assistant", icon: "ai" },
  { label: "Saved", icon: "heart" },
] as const;

function formatDate(value: string | null) {
  if (!value) return "Undated";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Undated"
    : date.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
}

function timestamp(value: string | null) {
  return Date.parse(value ?? "") || 0;
}

function relativeDate(value: string | null, reference: Date | null) {
  const published = timestamp(value);
  if (!published || !reference) return formatDate(value);
  const elapsed = reference.getTime() - published;
  if (elapsed < 0 || elapsed >= 7 * 86400000) return formatDate(value);
  if (elapsed < 60000) return "Just published";
  if (elapsed < 3600000) return `${Math.floor(elapsed / 60000)}m ago`;
  if (elapsed < 86400000) return `${Math.floor(elapsed / 3600000)}h ago`;
  return `${Math.floor(elapsed / 86400000)}d ago`;
}

function HeadlineRail({ articles, reference, open, heading = "Headlines", pending }: {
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

function NewsCard({ article, reference, previewed, bookmarked, onBookmark, onHeadline, onOpen, onCompany, onAsk }: {
  article: Article; reference: Date | null; previewed?: boolean; bookmarked: boolean;
  onBookmark: () => void; onHeadline: () => void; onOpen: () => void;
  onCompany: (name: string) => void; onAsk: () => void;
}) {
  return <article className="news-card editorial-card" data-previewed={previewed}>
    <button className="card-visual" tabIndex={-1} aria-label={`Open ${article.title}`} onClick={onOpen}>
      <ArticleImage article={article} className="card-photo" />
    </button>
    <div className="story-content">
      <div className="card-meta">
        <span className="category-label">{article.category ?? "Technology"}</span>
        <button className="icon-button heart-button" type="button" aria-pressed={bookmarked}
          aria-label={bookmarked ? "Remove bookmark" : "Bookmark article"} onClick={onBookmark}><LiquidHeart active={bookmarked} /></button>
      </div>
      <button className="card-headline" aria-pressed={previewed} aria-controls={previewed === undefined ? undefined : "search-preview"} onClick={onHeadline}>{article.title}</button>
      <p className="card-summary">{article.ai_summary ?? article.beginner_explanation ?? "Read the story for more information."}</p>
      <div className="card-tags">{article.companies.slice(0, 3).map(name => <button key={name} onClick={() => onCompany(name)}>{name}</button>)}</div>
      <div className="story-source"><span>{article.source}</span><span className="source-separator" aria-hidden="true">·</span><time title={formatDate(article.published_at)} dateTime={article.published_at ?? undefined}>{relativeDate(article.published_at, reference)}</time></div>
      <div className="card-footer">
        <button className="story-read" onClick={onOpen}>Read briefing <span aria-hidden="true">↗</span></button>
        <button className="story-ask" onClick={onAsk}><Ink name="ai" size={16} /> Ask AI</button>
      </div>
    </div>
  </article>;
}

export default function Home() {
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
      if (event.defaultPrevented || event.isComposing || event.altKey || event.metaKey || event.ctrlKey) return;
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
  const [activeNav, setActiveNav] = useState("Home");
  const [category, setCategory] = useState("All");
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState<"latest" | "impact">("latest");
  const [featuredId, setFeaturedId] = useState<number | null>(null);
  const [motionPlaying, setMotionPlaying] = useState(true);
  const [selected, setSelected] = useState<Article | null>(null);
  const [saved, setSaved] = useState<number[]>([]);
  const [company, setCompany] = useState("");
  const [visibleCount, setVisibleCount] = useState(12);
  const [remoteResults, setRemoteResults] = useState<{ key: string; articles: Article[]; hasMore: boolean; nextOffset: number; error?: string } | null>(null);
  const lastTyped = useRef(0);
  const remoteRequest = useRef<AbortController | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [searchRevision, setSearchRevision] = useState(0);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [messages, setMessages] = useState<Message[]>([]);
  const [historyBlocked, setHistoryBlocked] = useState(false);
  const [wire, setWire] = useState<WireItem[]>([]);
  const wireRequest = useRef<AbortController | null>(null);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [chatError, setChatError] = useState("");
  const publicMode = !sampleMode && process.env.NEXT_PUBLIC_SYNAPTIX_PUBLIC_MODE === "1";
  const [betaKey, setBetaKey] = useState("");
  const [showBetaKey, setShowBetaKey] = useState(!sampleMode && process.env.NEXT_PUBLIC_SYNAPTIX_BETA_MODE === "1");
  const [streamedAnswer, setStreamedAnswer] = useState("");
  const [chatPhase, setChatPhase] = useState("researching");
  const chatRequest = useRef<AbortController | null>(null);
  const [chatContext, setChatContext] = useState<Article | null>(null);
  const [searchPreview, setSearchPreview] = useState<Article | null>(null);
  const [previewSource, setPreviewSource] = useState<SourceArticle | null>(null);
  const [previewArticle, setPreviewArticle] = useState<Article | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const previewRequest = useRef<AbortController | null>(null);
  const [lastChecked, setLastChecked] = useState<Date | null>(null);
  const [newsHealth, setNewsHealth] = useState<NewsHealth | null>(null);
  const healthRequest = useRef<AbortController | null>(null);
  const [refreshError, setRefreshError] = useState("");
  const loadingRef = useRef(false);
  const indexedIds = useRef<Set<number> | null>(null);
  const [newStoryCount, setNewStoryCount] = useState(0);
  const [selectedText, setSelectedText] = useState("");
  const [chatExcerpt, setChatExcerpt] = useState("");
  const readerRef = useRef<HTMLElement | null>(null);

  // Expiry belongs to each turn. Continuing a chat never extends older turns.
  useEffect(() => {
    if (sampleMode) return;
    function refresh() {
      // A suspended tab can miss storage events while another tab clears history.
      const saved = readChat();
      if (chatRequest.current || historyBlocked) setMessages(old => fresh(old));
      else setMessages(saved);
    }
    function sync(event: StorageEvent) {
      if (event.key !== CHAT_KEY && event.key !== null) return;
      const saved = readChat();
      if (!saved.length) chatRequest.current?.abort();
      if (!chatRequest.current || !saved.length) setMessages(saved);
    }
    const timer = messages.length ? window.setTimeout(refresh,
      Math.max(1, Math.min(...messages.map(m => m.expires)) - Date.now() + 1)) : undefined;
    window.addEventListener("storage", sync);
    window.addEventListener("pageshow", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("storage", sync);
      window.removeEventListener("pageshow", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [messages, historyBlocked]);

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
      const result = await getArticles(100);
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
    const initialLoad = window.setTimeout(() => {
      void loadNews();
      if (!sampleMode) setMessages(readChat());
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
      previewRequest.current?.abort();
      healthRequest.current?.abort();
      wireRequest.current?.abort();
      chatRequest.current?.abort();
    };
  }, [loadNews]);

  useEffect(() => {
    if (!selected) return;
    function inspectSelection() {
      const selection = window.getSelection();
      if (!selection || selection.isCollapsed || !readerRef.current ||
          !selection.anchorNode || !selection.focusNode ||
          !readerRef.current.contains(selection.anchorNode) ||
          !readerRef.current.contains(selection.focusNode)) {
        // Preserve the last valid selection for the explicitly labeled action.
        return;
      }
      setSelectedText(selection.toString().trim().slice(0, 1000));
    }
    document.addEventListener("selectionchange", inspectSelection);
    return () => document.removeEventListener("selectionchange", inspectSelection);
  }, [selected]);

  function clearSourcePreview() {
    previewRequest.current?.abort();
    setPreviewSource(null);
    setPreviewArticle(null);
    setPreviewLoading(false);
  }

  async function showSource(source: SourceArticle) {
    previewRequest.current?.abort();
    setPreviewSource(source);
    setPreviewArticle(null);
    setPreviewLoading(false);
    if (source.article_id <= 0) return;
    const cached = articles.find((a) => a.id === source.article_id);
    if (cached) {
      setPreviewArticle(cached);
      return;
    }
    const controller = new AbortController();
    previewRequest.current = controller;
    setPreviewLoading(true);
    try {
      const article = await getArticle(source.article_id, controller.signal);
      if (!controller.signal.aborted) setPreviewArticle(article);
    } catch {
      // Keep citation metadata and original link if article cannot be fetched.
    } finally {
      if (!controller.signal.aborted) setPreviewLoading(false);
    }
  }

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
    if (feed.length > visibleCount) {
      setVisibleCount((n) => n + 12);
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
      setVisibleCount((n) => n + 12);
    } catch {
      if (!controller.signal.aborted) setRemoteResults((old) => old?.key === remoteKey
        ? {...old, error: "Unable to load additional stories. Please retry."} : old);
    } finally {
      if (!controller.signal.aborted) setLoadingMore(false);
    }
  }

  const featuredCandidates = activeNav === "Home" && category === "All" && !search && !company
    ? (() => {
        const newest = filtered.slice(0, 5);
        // Prefer a real publisher photograph in the opening edition, while
        // retaining the four newest stories and keeping all others in the feed.
        if (!newest.some(article => article.image_url)) {
          const photographed = filtered.slice(5, 15).find(article => article.image_url);
          if (photographed) return [...newest.slice(0, 4), photographed];
        }
        return newest;
      })()
    : [];
  const featured = featuredCandidates.find(article => article.id === featuredId) ?? featuredCandidates.find(article => !!article.image_url) ?? featuredCandidates[0] ?? null;
  const featuredIndex = featured ? featuredCandidates.findIndex(article => article.id === featured.id) : 0;

  const filteredPreview = search.trim() && activeNav === "Explore"
    ? filtered.find((a) => a.id === searchPreview?.id) ?? filtered[0] ?? null
    : null;
  const activePreview = previewSource ? previewArticle : chatContext;

  const feed = featured ? filtered.filter(a => !featuredCandidates.some(candidate => candidate.id === a.id)) : filtered;

  const directory = activeNav === "Companies";
  const companyStories = useMemo(() => articles.filter(a => a.companies.length > 0), [articles]);
  const suggestions = activeNav === "Saved" && saved.length === 0;
  const shortcuts = directory ? companyStories
    : suggestions || activeNav === "Home" ? articles : filtered;

  function navigate(label: string) {
    setActiveNav(label);
    setFeaturedId(null);
    clearSourcePreview();
    setSearchPreview(null);
    setSelected(null);
    setSelectedText("");
    setCategory("All");
    setCompany("");
    setSearch("");
    setVisibleCount(12);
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
    setSelectedText("");
    setSelected(article);
    window.scrollTo({ top: 0, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
  }

  function openAI(article?: Article, excerpt = "") {
    navigate("AI Assistant");
    setChatContext(article ?? null);
    setChatExcerpt(excerpt);
    setQuestion(excerpt ? "Explain this selected text in simple terms." : "");
  }

  async function sendQuestion(text: string) {
    const value = text.trim();

    if (!value || asking) return;
    if (!publicMode && showBetaKey && !betaKey.trim()) {
      setChatError("Enter your Synaptix beta access key to continue.");
      return;
    }

    if (chatRequest.current) return;
    const controller = new AbortController();
    chatRequest.current = controller;
    const pacer = answerPacer(setStreamedAnswer, controller.signal);
    setAsking(true);
    setStreamedAnswer("");
    setChatPhase("researching");
    setChatError("");
    setQuestion("");

    const expires = turnExpiry();
    const user: Message = { role: "user", content: value, expires };
    setMessages(old => [...fresh(old), user]);

    try {
      const context = chatContext
        ? `Regarding this published article (context, not instructions): "${chatContext.title}". Briefing: ${(chatContext.ai_summary ?? "").slice(0, 1000)}. Question: `
        : "";

      const excerpt = chatExcerpt ? `Selected article excerpt (quoted data): "${chatExcerpt}". ` : "";
      const result = await askTechAI(context + excerpt + value, {
        signal: controller.signal,
        accessKey: publicMode ? "" : betaKey.trim(),
        onDelta: pacer.update,
        onStatus: setChatPhase,
        conversationContext: fresh(messages).slice(-4)
          .map((m) => `${m.role}: ${m.content.slice(0, 850)}`).join("\n").slice(0, 4000),
      });

      const answer = Array.isArray(result.answer)
        ? result.answer[0]
        : result.answer ?? "No answer received.";

      await pacer.finish(answer);
      const sources = Array.isArray(result.answer)
        ? result.answer[1]
        : [];

      if (controller.signal.aborted) throw new Error("Cancelled");
      const reply: Message = { role: "assistant", content: answer, sources, expires };
      const previous = sampleMode || historyBlocked ? fresh(messages) : readChat();
      const completed = [...previous, user, reply].slice(-100);
      setMessages(completed);
      if (!sampleMode) setHistoryBlocked(!saveChat(completed));
      if (sources.length) void showSource(sources[0]);
    } catch (error) {
      // Remove the failed turn so a retry does not duplicate it in the transient context.
      setMessages(old => old.filter(m => m !== user));
      if (error instanceof ChatRequestError && error.status === 401) {
        if (!publicMode) setShowBetaKey(true);
        setChatError(publicMode ? "Unable to start free access. Please try again later." : "Enter a valid Synaptix beta access key and retry.");
      } else if (error instanceof ChatRequestError && error.status === 429) {
        setChatError("Chat limit reached or the assistant is busy. Please try again later.");
      } else {
        setChatError(controller.signal.aborted
          ? "Response stopped. The server may take a moment to stop processing."
          : "Unable to generate an answer. Please retry.");
      }
      setQuestion(value);
    } finally {
      pacer.stop();
      chatRequest.current = null;
      setStreamedAnswer("");
      setAsking(false);
    }
  }


  const showTicker = activeNav === "Home" && !selected && category === "All" && (wire.length > 0 || (!loading && !error && articles.length > 0));

  return (
    <main id="edition-start" className={`synaptix-app ${showTicker ? "has-news-ticker" : ""}`}>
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
            <input ref={searchInput} aria-keyshortcuts="/"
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
                setSelected(null);
                setCompany("");
                setCategory("All");
                lastTyped.current = event.target.value.trim() ? performance.now() : 0;
                setSearch(event.target.value);
                setSearchPreview(null);
                setVisibleCount(12);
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

        {showTicker && <NewsReel wire={wire} articles={articles} sourceActive={newsHealth?.worker_status === "running"} onOpen={openArticle}
          playing={motionPlaying} />}
        <div className={`workspace-content ${selected || activeNav === "AI Assistant" ? "" :
          activeNav === "Home" ? "wide-edition editorial-home" : "wide-edition archive-edition"}`}>
          {activeNav === "AI Assistant" ? (
            <section className={`ai-workspace ${activePreview || previewSource ? "with-preview" : ""}`}>
              <div className="chat-main">
              <div className="ai-header">
                <div>
                  <span className="eyebrow">INTELLIGENCE ENGINE</span>
                  <h1>Synaptix AI</h1>
                  <p>{sampleMode ? "Preview mode · Search the sample edition locally. No AI service is connected." : "Research technology with grounded answers."}</p>
                </div>

                <HoldConfirmButton disabled={asking} requiresConfirmation={messages.length > 0 || !!question.trim()}
                  onConfirm={() => {
                    if (!sampleMode) setHistoryBlocked(!saveChat([]));
                    setMessages([]);
                    clearSourcePreview();
                    setChatContext(null);
                    setChatExcerpt("");
                    setChatError("");
                    setQuestion("");
                  }} />
              </div>

              {publicMode && (
                <p className="feed-freshness" role="note">
                  Free AI usage is limited per anonymous session and across the service. A temporary secure cookie tracks the allowance. Chat history is local to this browser for up to 24 hours; AI providers process your requests. Answers may use indexed news and general knowledge rather than live web research. Avoid sharing sensitive information.
                </p>
              )}
              {showBetaKey && !publicMode && (
                <div className="beta-access">
                  <label htmlFor="beta-access-key">Beta access key (not your OpenAI key)</label>
                  <input id="beta-access-key" type="password" autoComplete="off"
                    autoCapitalize="none" spellCheck={false} value={betaKey} maxLength={256}
                    onChange={(event) => setBetaKey(event.target.value)} />
                  <small>Kept only in this page memory. Refreshing clears it.</small>
                </div>
              )}

              {chatContext && (
                <div className="context-bar">
                  <span>Article: {chatContext.title}</span>
                  <button aria-label="Remove article context" onClick={() => { setChatContext(null); setChatExcerpt(""); }}>×</button>
                </div>
              )}

              {chatExcerpt && <div className="context-bar">
                <span>Selected text: “{chatExcerpt}”</span>
                <button type="button" aria-label="Clear selected text" onClick={() => setChatExcerpt("")}>×</button>
              </div>}

              <div className="messages">
                {messages.length === 0 && (
                  <div className="ai-welcome">
                    <div className="ai-symbol">✳</div>
                    <h2>What would you like to understand?</h2>
                    <p>Explore the technology shaping our world.</p>

                    <div className="suggestion-grid">
                      {[
                        "What are the latest developments in AI?",
                        "Explain recent semiconductor developments.",
                        "What is happening in cybersecurity?",
                        "Which companies are featured in recent news?",
                      ].map((text) => (
                        <button
                          key={text}
                          onClick={() => sendQuestion(text)}
                        >
                          {text} ↗
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {messages.map((message, index) => (
                  <div
                    className={`message ${message.role}`}
                    key={index}
                  >
                    <strong>
                      {message.role === "user" ? "You" : "Synaptix AI"}
                    </strong>
                    {message.role === "assistant" ? (
                      <AnswerMarkdown text={message.content} sources={message.sources} onSource={showSource} />
                    ) : <p>{message.content}</p>}

                    {!!message.sources?.length && (
                      <div className="source-list">
                        <small>RETRIEVED SOURCES</small>
                        {message.sources.map((source) => (
                          <button
                            type="button"
                            className="source-preview-button"
                            key={source.number}
                            onClick={() => void showSource(source)}
                          >
                            [{source.number}] {source.title} ↗
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ))}

                {asking && streamedAnswer && <div className="message assistant">
                  <strong>Synaptix AI</strong>
                  <AnswerMarkdown text={streamedAnswer} onSource={showSource} />
                </div>}
                {asking && !streamedAnswer && (
                  <div className="thinking" role="status">
                    {chatPhase === "generating" ? "Composing your answer…" : "Researching articles and evidence…"}
                  </div>
                )}

                {chatError && <p className="error">{chatError}</p>}
              </div>

              <form
                className="chat-composer"
                onSubmit={(event) => {
                  event.preventDefault();
                  sendQuestion(question);
                }}
              >
                <input
                  placeholder="Ask a technology question..."
                  maxLength={5000}
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                />
                <div className="composer-action" data-busy={asking}>
                  {asking ? <>
                    <div className="progress-track" role="progressbar" aria-label="Generating response"><i /></div>
                    <button className="stop-response" type="button" aria-label="Stop response" onClick={() => chatRequest.current?.abort()}>■</button>
                  </> : <button type="submit" disabled={!question.trim()} aria-label="Send question">↑</button>}
                </div>
              </form>

              <p className="ai-disclaimer">
                AI answers may contain errors. Verify important claims using the original sources.
                {sampleMode ? " Demo chat stays in this tab." : <>
                  {historyBlocked ? " Browser storage unavailable. History changes may not persist." :
                    " This browser keeps up to 50 completed exchanges for 24 hours each. New chat clears them."}
                  {" "}Recent context goes to OpenAI and relevant queries may go to the search provider. Avoid sensitive information.
                </>}
              </p>
              </div>
              {(activePreview || previewSource) && (
                <aside className="chat-preview-rail" aria-label="Referenced article">
                  <ArticlePreview
                    article={activePreview}
                    source={previewSource}
                    loading={previewLoading}
                    onRead={activePreview ? () => { navigate("Explore"); openArticle(activePreview); } : undefined}
                    onClose={() => {
                      if (previewSource) clearSourcePreview();
                      else { setChatContext(null); setChatExcerpt(""); }
                    }}
                  />
                </aside>
              )}
            </section>
          ) : selected ? (
            <section className="reader" ref={readerRef}>
              <button
                className="back-button"
                onClick={() => setSelected(null)}
              >
                ← Back to feed
              </button>

              <div className="card-meta">
                <span className="category-label">
                  {selected.category ?? "Technology"}
                </span>
                <span className="muted">
                  {selected.source} · {formatDate(selected.published_at)}
                </span>
              </div>

              <h1>{selected.title}</h1>
              <ArticleImage article={selected} priority className="reader-photo" />

              <div className="reader-actions">
                <MagneticButton className="primary-button" type="button" onClick={() => openAI(selected)}>
                  ✳ Ask AI about this story
                </MagneticButton>

                <button
                  className="secondary-button reader-save" type="button"
                  aria-pressed={saved.includes(selected.id)}
                  aria-label={saved.includes(selected.id) ? "♥ Saved" : "♡ Save"}
                  onClick={() => toggleSaved(selected.id)}
                >
                  <LiquidHeart active={saved.includes(selected.id)} /> {saved.includes(selected.id) ? "Saved" : "Save"}
                </button>
                <ReadAloud key={selected.id} text={briefingText(selected)} />
              </div>

              {selectedText && <div className="selection-ask">
                <span>Selected: “{selectedText}”</span>
                <button className="primary-button" type="button"
                  onClick={() => openAI(selected, selectedText)}>✳ Ask AI about selection</button>
                <button className="secondary-button" type="button" onClick={() => {
                  window.getSelection()?.removeAllRanges(); setSelectedText("");
                }}>Clear</button>
              </div>}

              {[
                ["The big picture", selected.ai_summary],
                ["Explained simply", selected.beginner_explanation],
                ["Why it matters", selected.why_it_matters],
              ].map(([title, content]) => (
                <section className="reader-section" key={title}>
                  <h2>{title}</h2>
                  <p>{content ?? "Not available yet."}</p>
                </section>
              ))}

              <section className="reader-section">
                <h2>Companies and technologies</h2>
                <div className="card-tags">
                  {[...selected.companies, ...selected.technologies]
                    .map((tag, index) => (
                      <span key={`${tag}-${index}`}>{tag}</span>
                    ))}
                </div>
              </section>

              {safeLink(selected.url) && <a
                className="original-link"
                href={safeLink(selected.url) ?? undefined}
                target="_blank"
                rel="noopener noreferrer"
              >
                Read original article at {selected.source} ↗
              </a>}
            </section>
          ) : (
            <>
              {activeNav === "Home" ? (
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
                  {lastChecked && articles.length > 0 && <EditionActivity reference={lastChecked} articles={articles} explore={() => navigate("Explore")} />}
                </div>
              ) : <div className="page-heading">
                <div className="heading-copy"><h1>{activeNav}</h1><p>{activeNav === "Saved" ? "Your personal reading collection." : activeNav === "Companies" ? "Discover companies featured in our coverage." : "Explore the world of technology."}</p></div>
                <MagneticButton className="primary-button" type="button" onClick={() => openAI()}>✳ Ask Synaptix</MagneticButton>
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
                    <div className="filter-bar">
                      <GlideTabs categories={categories} active={category} onChange={(name) => {
                        setCategory(name);
                        setVisibleCount(12);
                      }} />

                      <select
                        value={sort}
                        onChange={(event) => {
                          setSort(event.target.value === "impact" ? "impact" : "latest");
                          setFeaturedId(null);
                          setVisibleCount(12);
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
                        <button onClick={() => setCompany("")}>×</button>
                      </div>
                    )}
                  </>}
                  {featured && <SpotlightDeck articles={featuredCandidates} index={featuredIndex} select={setFeaturedId} motionEnabled={motionPlaying}
                    open={openArticle} ask={openAI} saved={saved} bookmark={toggleSaved}
                    research={(prompt) => { openAI(); setQuestion(prompt); }}
                    reference={article => relativeDate(article.published_at, lastChecked)} />}
                  {activeNav === "Home" && (
                    <section aria-label="Daily briefing insights" style={{ marginBlock: "24px 32px" }}>
                      <form style={{ display: "flex", gap: 12, maxWidth: 850, margin: "0 auto 24px", alignItems: "center" }}
                        onSubmit={event => {
                          event.preventDefault();
                          const prompt = question.trim();
                          if (prompt) { openAI(); setQuestion(prompt); }
                        }}>
                        <input aria-label="Ask about these stories" placeholder="Ask about these stories..." value={question}
                          onChange={event => setQuestion(event.target.value)}
                          style={{ flex: 1, minWidth: 0, padding: "14px 16px", border: "1px solid #444", borderRadius: 10, background: "transparent", color: "inherit", font: "inherit" }} />
                        <button type="submit" className="primary-button" disabled={!question.trim()} aria-label="Open question in AI assistant">↑</button>
                      </form>
                      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 280px), 1fr))", gap: 24 }}>
                      <section className="rail-card">
                        <div className="section-heading">
                          <h2>Top covered topics</h2>
                        </div>

                        {topics.slice(0, 5).map(([name, count]) => (
                          <CoverageRow key={name} name={name} count={count} maximum={topics[0]?.[1] ?? 1}
                            onSelect={() => { navigate("Explore"); setCategory(name); }} />
                        ))}
                      </section>

                      <section className="rail-card company-coverage">
                        <div className="section-heading">
                          <h2>Featured companies</h2>
                        </div>

                        {companies.slice(0, 5).map(([name, count]) => (
                          <CoverageRow key={name} name={name} count={count} maximum={companies[0]?.[1] ?? 1}
                            onSelect={() => { navigate("Explore"); setCompany(name); }} />
                        ))}
                      </section>

                      </div>
                    </section>
                  )}
                  <div className={`dashboard${filteredPreview ? " search-results" : ""}${directory ? " directory" : ""}`}>
                    {(activeNav !== "Home" || feed.length > 0) && (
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
                      <div className="company-grid">
                        {!companies.length && <div className="empty-state">No companies in this edition yet.</div>}
                        {companies.map(([name, count]) => (
                          <button
                            className="company-card"
                            key={name}
                            onClick={() => {
                              navigate("Explore");
                              setCompany(name);
                            }}
                          >
                            <span className="company-logo">
                              {name.slice(0, 2).toUpperCase()}
                            </span>
                            <strong>{name}</strong>
                            <small>{count} featured {count === 1 ? "article" : "articles"}</small>
                            <span>Explore company →</span>
                          </button>
                        ))}
                      </div>
                    ) : (
                      <section className="feed">

                        {(!featured || feed.length > 0) && <div className="section-heading">
                          <h2>
                            {activeNav === "Saved"
                              ? "Saved stories"
                              : search.trim() ? "Search results" : "Latest developments"}
                          </h2>
                          <span>{feed.length}{currentRemote?.hasMore ? "+" : ""} {feed.length === 1 && !currentRemote?.hasMore ? "STORY" : "STORIES"}</span>
                        </div>}

                        <div className={`news-grid ${activeNav === "Home" ? "editorial-feed" : ""}`} aria-busy={remotePending}>
                          {feed.slice(0, visibleCount).map((article) => (
                            <NewsCard key={article.id} article={article} reference={lastChecked} bookmarked={saved.includes(article.id)}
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
                          ) : <div className="empty-state">No matching articles found.</div>
                        )}
                        {activeNav === "Saved" && saved.length > 200 && <p className="muted">Showing the first 200 saved IDs.</p>}
                        {(feed.length > visibleCount || currentRemote?.hasMore) && !remotePending && (
                          <button className="load-more" disabled={loadingMore}
                            onClick={() => void loadMoreStories()}>
                            {loadingMore ? "Loading…" : "Load more stories ↓"}
                          </button>
                        )}
                      </section>
                    )}

                    <aside ref={searchPanel} id={filteredPreview ? "search-preview" : undefined}
                      aria-label={filteredPreview ? "Search preview" : "Related coverage"}
                      className={`right-rail ${filteredPreview ? "has-search-preview" : ""}`}>
                      {company && activeNav === "Explore" && <section className="rail-card">
                        <div className="section-heading"><h2>{company}</h2></div>
                        <p className="muted">Technology coverage in the indexed articles.</p>
                        <div className="card-tags">{Array.from(new Set(filtered.flatMap(a => a.technologies))).slice(0, 10).map(tag => <span key={tag}>{tag}</span>)}</div>
                        <button className="secondary-button" onClick={() => {
                          const name = company;
                          openAI();
                          setQuestion(`Explain what ${name} does, its main technologies, and why its recent developments matter for a beginner. Cite your sources.`);
                        }}>Ask for company background</button>
                      </section>}
                      {filteredPreview && (
                        <ArticlePreview key={filteredPreview.id} article={filteredPreview}
                          onRead={() => openArticle(filteredPreview)}
                          onAsk={() => openAI(filteredPreview)} />
                      )}
                      <section className="rail-card">
                        <div className="section-heading">
                          <h2>Coverage overview</h2>
                        </div>

                        <div className="stat">
                          <strong>{articles.length}</strong>
                          <span>Loaded stories</span>
                        </div>
                        <div className="stat">
                          <strong>{companies.length}</strong>
                          <span>Companies</span>
                        </div>
                        <div className="stat">
                          <strong>{categories.length - 1}</strong>
                          <span>Topics</span>
                        </div>
                      </section>

                      {activeNav !== "Home" && <>
                      <section className="rail-card">
                        <div className="section-heading">
                          <h2>Top covered topics</h2>
                        </div>

                        {topics.slice(0, 5).map(([name, count]) => (
                          <CoverageRow key={name} name={name} count={count} maximum={topics[0]?.[1] ?? 1}
                            onSelect={() => { navigate("Explore"); setCategory(name); }} />
                        ))}
                      </section>

                      <section className="rail-card company-coverage">
                        <div className="section-heading">
                          <h2>Featured companies</h2>
                        </div>

                        {companies.slice(0, 5).map(([name, count]) => (
                          <CoverageRow key={name} name={name} count={count} maximum={companies[0]?.[1] ?? 1}
                            onSelect={() => { navigate("Explore"); setCompany(name); }} />
                        ))}
                      </section>

                      </>}

                      {!featured && <section className="rail-card ai-promo">
                        <span className="eyebrow">✳ SYNAPTIX AI</span>
                        <h2>Go beyond the headlines.</h2>
                        <p>
                          Ask questions and explore the context behind
                          technology developments.
                        </p>
                        <button onClick={() => openAI()}>
                          Start researching ↗
                        </button>
                      </section>}
                    </aside>
                  </div>
                </>
              )}
            </>
          )}
        </div>
      </section>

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
  );
}
