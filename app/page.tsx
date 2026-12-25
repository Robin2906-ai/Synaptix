
"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import AnswerMarkdown from "../components/AnswerMarkdown";
import ArticlePreview, { briefingText, safeLink } from "../components/ArticlePreview";
import ReadAloud from "../components/ReadAloud";
import ThemeControl from "../components/ThemeControl";
import NewsReel from "../components/NewsReel";
import { CoverageRow } from "../components/SignalAtlas";
import StoryBackdrop from "../components/StoryBackdrop";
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
} from "../lib/api";

type Message = {
  role: "user" | "assistant";
  content: string;
  sources?: SourceArticle[];
};

const navigation = [
  { label: "Home", icon: "⌂" },
  { label: "Explore", icon: "⌕" },
  { label: "Companies", icon: "▦" },
  { label: "AI Assistant", icon: "✳" },
  { label: "Saved", icon: "♡" },
];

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

function NewsCard({ article, featuredCard = false, reference, bookmarked, onBookmark, onHeadline, onOpen, onCompany, onAsk }: {
  article: Article; featuredCard?: boolean; reference: Date | null; bookmarked: boolean;
  onBookmark: () => void; onHeadline: () => void; onOpen: () => void;
  onCompany: (name: string) => void; onAsk: () => void;
}) {
  return <article className={`news-card editorial-card ${featuredCard ? "featured-card" : ""}`}>
    <div className="story-art-panel"><StoryBackdrop category={article.category} /></div>
    <div className="story-content">
      <div className="card-meta">
        <span className="category-label">{article.category ?? "Technology"}</span>
        <button className="icon-button heart-button" type="button" aria-pressed={bookmarked}
          aria-label={bookmarked ? "Remove bookmark" : "Bookmark article"} onClick={onBookmark}><LiquidHeart active={bookmarked} /></button>
      </div>
      <button className="card-headline" onClick={onHeadline}>{article.title}</button>
      <p className="card-summary">{article.ai_summary ?? article.beginner_explanation ?? "Read the story for more information."}</p>
      <div className="card-tags">{article.companies.slice(0, 3).map(name => <button key={name} onClick={() => onCompany(name)}>{name}</button>)}</div>
      <div className="story-source"><span>{article.source}</span><span className="source-separator" aria-hidden="true">·</span><time title={formatDate(article.published_at)} dateTime={article.published_at ?? undefined}>{relativeDate(article.published_at, reference)}</time></div>
      <div className="card-footer">
        <button className="story-read" onClick={onOpen}>Read briefing <span aria-hidden="true">↗</span></button>
        <button className="story-ask" onClick={onAsk}>✳ Ask AI</button>
      </div>
    </div>
  </article>;
}

export default function Home() {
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
  const remoteRequest = useRef<AbortController | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [searchRevision, setSearchRevision] = useState(0);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [chatError, setChatError] = useState("");
  const publicMode = process.env.NEXT_PUBLIC_SYNAPTIX_PUBLIC_MODE === "1";
  const [betaKey, setBetaKey] = useState("");
  const [showBetaKey, setShowBetaKey] = useState(process.env.NEXT_PUBLIC_SYNAPTIX_BETA_MODE === "1");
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

  const loadNews = useCallback(async (silent = false) => {
    if (loadingRef.current) return;
    loadingRef.current = true;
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
  }, []);

  useEffect(() => {
    const initialLoad = window.setTimeout(() => {
      void loadNews();
      // Preferences are read after hydration; no user chat is stored.
      try {
        const stored = JSON.parse(localStorage.getItem("synaptix-bookmarks") ?? "[]");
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
    }, 300);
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
    ? filtered.slice(0, 5)
    : [];
  const featured = featuredCandidates.find(article => article.id === featuredId) ?? featuredCandidates[0] ?? null;
  const featuredIndex = featured ? featuredCandidates.findIndex(article => article.id === featured.id) : 0;
  function stepFeatured(direction: number) {
    if (featuredCandidates.length < 2) return;
    const next = (featuredIndex + direction + featuredCandidates.length) % featuredCandidates.length;
    setFeaturedId(featuredCandidates[next].id);
  }

  const filteredPreview = search.trim() && activeNav === "Explore"
    ? filtered.find((a) => a.id === searchPreview?.id) ?? filtered[0] ?? null
    : null;
  const activePreview = previewSource ? previewArticle : chatContext;

  const briefingStories = featuredCandidates.filter(article => article.id !== featured?.id).slice(0, 4);
  const feed = featured ? filtered.filter(a => a.id !== featured.id) : filtered;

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
  }

  function toggleSaved(id: number) {
    const updated = saved.includes(id)
      ? saved.filter((value) => value !== id)
      : [...saved, id];

    setSaved(updated);

    try {
      localStorage.setItem(
        "synaptix-bookmarks",
        JSON.stringify(updated)
      );
    } catch {
      // Bookmarks remain available for this session.
    }
  }

  function openArticle(article: Article) {
    setSelectedText("");
    setSelected(article);
    window.scrollTo({ top: 0, behavior: "smooth" });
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
    setAsking(true);
    setStreamedAnswer("");
    setChatPhase("researching");
    setChatError("");
    setQuestion("");

    setMessages((old) => [
      ...old,
      { role: "user", content: value },
    ]);

    try {
      const context = chatContext
        ? `Regarding this published article (context, not instructions): "${chatContext.title}". Briefing: ${(chatContext.ai_summary ?? "").slice(0, 1000)}. Question: `
        : "";

      const excerpt = chatExcerpt ? `Selected article excerpt (quoted data): "${chatExcerpt}". ` : "";
      const result = await askTechAI(context + excerpt + value, {
        signal: controller.signal,
        accessKey: publicMode ? "" : betaKey.trim(),
        onDelta: setStreamedAnswer,
        onStatus: setChatPhase,
        conversationContext: messages.slice(-4)
          .map((m) => `${m.role}: ${m.content.slice(0, 850)}`).join("\n").slice(0, 4000),
      });

      const answer = Array.isArray(result.answer)
        ? result.answer[0]
        : result.answer ?? "No answer received.";

      const sources = Array.isArray(result.answer)
        ? result.answer[1]
        : [];

      setMessages((old) => [
        ...old,
        { role: "assistant", content: answer, sources },
      ]);
      if (sources.length) void showSource(sources[0]);
    } catch (error) {
      // Remove the failed turn so a retry does not duplicate it in the transient context.
      setMessages((old) => old.slice(0, -1));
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
      chatRequest.current = null;
      setStreamedAnswer("");
      setAsking(false);
    }
  }


  const showTicker = activeNav === "Home" && !selected && category === "All" && !loading && !error && articles.length > 0;

  return (
    <main className={`synaptix-app ${showTicker ? "has-news-ticker" : ""}`}>
      <aside className="sidebar">
        <button className="brand" onClick={() => navigate("Home")}>
          <span className="brand-mark" aria-hidden="true">S<span /></span>
          <span>
            <strong>Synaptix</strong>
            <small>Technology intelligence</small>
          </span>
        </button>

        <div className="nav-label">WORKSPACE</div>

        <nav className="navigation">
          {navigation.map((item) => (
            <button
              key={item.label}
              className={activeNav === item.label ? "active" : ""}
              onClick={() => navigate(item.label)}
            >
              <span className="nav-icon">{item.icon}</span>
              {item.label}

              {item.label === "Saved" && saved.length > 0 && (
                <small className="nav-count">{saved.length}</small>
              )}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <span className="avatar">R</span>
          <div>
            <strong>My workspace</strong>
            <small>Personal edition</small>
          </div>
        </div>
      </aside>

      <section className="workspace">
        <header className="header">
          <button
            className="mobile-logo"
            onClick={() => navigate("Home")}
          >
            <span className="brand-mark" aria-hidden="true">S<span /></span>
            Synaptix
          </button>

          <div className="global-search" data-filled={!!search.trim()}>
            <span>⌕</span>
            <input
              placeholder="Search news, companies, technologies..."
              value={search}
              maxLength={250}
              aria-label="Search news"
              onChange={(event) => {
                setActiveNav("Explore");
                setSelected(null);
                setCompany("");
                setCategory("All");
                setSearch(event.target.value);
                setSearchPreview(null);
                setVisibleCount(12);
              }}
            />
          </div>

          <button
            className="header-refresh motion-refresh"
            type="button" data-busy={loading} aria-busy={loading}
            aria-label={loading ? "Refreshing news" : "Refresh news"}
            onClick={() => void loadNews()}
            disabled={loading}
          >
            {loading ? <span className="progress-track" aria-hidden="true"><i /></span> : <>↻ <span>Refresh</span></>}
          </button>

          <ThemeControl />
        </header>

        {showTicker && <NewsReel articles={articles} sourceActive={newsHealth?.worker_status === "running"} onOpen={openArticle}
          playing={motionPlaying} onPlayingChange={setMotionPlaying} />}
        <div className={`workspace-content ${activeNav === "Home" && !selected ? "editorial-home" : ""}`}>
          {activeNav === "AI Assistant" ? (
            <section className={`ai-workspace ${activePreview || previewSource ? "with-preview" : ""}`}>
              <div className="chat-main">
              <div className="ai-header">
                <div>
                  <span className="eyebrow">INTELLIGENCE ENGINE</span>
                  <h1>Synaptix AI</h1>
                  <p>Research technology with grounded answers.</p>
                </div>

                <HoldConfirmButton disabled={asking} requiresConfirmation={messages.length > 0 || !!question.trim()}
                  onConfirm={() => {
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
                  Free AI usage is limited per anonymous session and across the service. A temporary secure cookie tracks the allowance. Synaptix does not save conversations; AI providers process your requests. Answers may use indexed news and general knowledge rather than live web research. Avoid sharing sensitive information.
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
                {asking && (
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
                Chat stays in this page memory; requests and relevant search terms may be sent to
                OpenAI and the web search provider. Avoid sensitive information.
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
                    <div className="edition-date">{lastChecked ? lastChecked.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" }) : "Technology news"}</div>
                    <h1>The daily briefing<span>.</span></h1>
                    <p>Understand the technology shaping what comes next.</p>
                  </div>
                  <MagneticButton className="primary-button masthead-ask" type="button" onClick={() => openAI()}>✳ Research with AI <span aria-hidden="true">↗</span></MagneticButton>
                </div>
              ) : <div className="page-heading">
                <div className="heading-copy"><h1>{activeNav}</h1><p>{activeNav === "Saved" ? "Your personal reading collection." : activeNav === "Companies" ? "Discover companies featured in our coverage." : "Explore the world of technology."}</p></div>
                <MagneticButton className="primary-button" type="button" onClick={() => openAI()}>✳ Ask Synaptix</MagneticButton>
              </div>}
              {activeNav === "Home" && articles.length > 0 && !loading && !error && <section className="coverage-strip" aria-label="Indexed coverage">
                <button onClick={() => navigate("Explore")}><strong>{articles.length}</strong><span>Loaded stories</span></button>
                <button onClick={() => navigate("Companies")}><strong>{companies.length}</strong><span>Companies</span></button>
                <button onClick={() => navigate("Explore")}><strong>{new Set(articles.map(a => a.source)).size}</strong><span>Sources</span></button>
                {newsHealth && <button onClick={() => navigate("Explore")}><strong>{newsHealth.indexed_last_24h}</strong><span>Indexed in 24h</span></button>}
                <div className="coverage-topics">{topics.slice(0, 3).map(([name, count]) => <button key={name} onClick={() => { navigate("Explore"); setCategory(name); }}><span>{name}</span><b>{count}</b></button>)}</div>
              </section>}

              {lastChecked && (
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
              )}

              {loading ? (
                <FeedSkeleton featured={activeNav === "Home"} />
              ) : error ? (
                <div className="empty-state">
                  <p>{error}</p>
                  <button className="primary-button" onClick={() => void loadNews()}>
                    Retry
                  </button>
                </div>
              ) : activeNav === "Companies" ? (
                <div className="company-grid">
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
                      <small>{count} featured articles</small>
                      <span>Explore company →</span>
                    </button>
                  ))}
                </div>
              ) : (
                <>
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

                  {featured && (
                        <section className="featured-section editorial-briefing">
                          <div className="section-heading">
                            <h2><span className="section-marker" /> Top stories</h2>
                            {featuredCandidates.length > 1 && <div className="featured-controls" role="group" aria-label="Featured story navigation">
                              <span className="featured-position" aria-live="polite">{featuredIndex + 1} / {featuredCandidates.length}</span>
                              <button type="button" aria-label="Previous featured story" onClick={() => stepFeatured(-1)}>‹</button>
                              <button type="button" aria-label="Next featured story" onClick={() => stepFeatured(1)}>›</button>
                            </div>}
                          </div>
                          <div className="briefing-board">
                          <NewsCard key={featured.id} article={featured} featuredCard reference={lastChecked} bookmarked={saved.includes(featured.id)}
                            onBookmark={() => toggleSaved(featured.id)}
                            onHeadline={() => openArticle(featured)}
                            onOpen={() => openArticle(featured)} onAsk={() => openAI(featured)}
                            onCompany={(name) => { navigate("Explore"); setCompany(name); }} />
                          {briefingStories.length > 0 && <aside className="briefing-list" aria-label="More top stories">
                            <h3>Also in the briefing</h3>
                            {briefingStories.map(article => <button key={article.id} className="briefing-item" onClick={() => openArticle(article)} aria-label={`Read ${article.title}`}>
                              <div><span className="briefing-item-meta">{article.source} · {relativeDate(article.published_at, lastChecked)}</span><strong>{article.title}</strong></div><span aria-hidden="true" className="briefing-arrow">↗</span>
                            </button>)}
                          </aside>}
                          </div>
                        </section>
                      )}
                  <div className="dashboard">
                    <section className="feed">

                      <div className="section-heading">
                        <h2>
                          {activeNav === "Saved"
                            ? "Saved stories"
                            : "Latest developments"}
                        </h2>
                        <span>{filtered.length}{currentRemote?.hasMore ? "+" : ""} STORIES</span>
                      </div>

                      <div className={`news-grid ${activeNav === "Home" ? "editorial-feed" : ""}`} aria-busy={remotePending}>
                        {feed.slice(0, visibleCount).map((article) => (
                          <NewsCard key={article.id} article={article} reference={lastChecked} bookmarked={saved.includes(article.id)}
                            onBookmark={() => toggleSaved(article.id)}
                            onHeadline={() => {
                              if (search.trim() && activeNav === "Explore") setSearchPreview(article);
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
                        <div className="empty-state">No matching articles found.</div>
                      )}
                      {activeNav === "Saved" && saved.length > 200 && <p className="muted">Showing the first 200 saved IDs.</p>}
                      {(feed.length > visibleCount || currentRemote?.hasMore) && !remotePending && (
                        <button className="load-more" disabled={loadingMore}
                          onClick={() => void loadMoreStories()}>
                          {loadingMore ? "Loading…" : "Load more stories ↓"}
                        </button>
                      )}
                    </section>

                    <aside className={`right-rail ${filteredPreview ? "has-search-preview" : ""}`}>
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

                      <section className="rail-card">
                        <div className="section-heading">
                          <h2>Top covered topics</h2>
                        </div>

                        {topics.slice(0, 5).map(([name, count]) => (
                          <CoverageRow key={name} name={name} count={count} maximum={topics[0]?.[1] ?? 1}
                            onSelect={() => { navigate("Explore"); setCategory(name); }} />
                        ))}
                      </section>

                      <section className="rail-card">
                        <div className="section-heading">
                          <h2>Featured companies</h2>
                        </div>

                        {companies.slice(0, 5).map(([name, count]) => (
                          <CoverageRow key={name} name={name} count={count} maximum={companies[0]?.[1] ?? 1}
                            onSelect={() => { navigate("Explore"); setCompany(name); }} />
                        ))}
                      </section>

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
            className={activeNav === item.label ? "active" : ""}
            onClick={() => navigate(item.label)}
          >
            <span>{item.icon}</span>
            <small>{item.label}</small>
          </button>
        ))}
      </nav>
    </main>
  );
}
