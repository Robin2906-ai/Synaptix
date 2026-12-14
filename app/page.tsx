
"use client";

import { useEffect, useMemo, useState } from "react";
import {
  getArticles,
  askTechAI,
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

export default function Home() {
  const [articles, setArticles] = useState<Article[]>([]);
  const [activeNav, setActiveNav] = useState("Home");
  const [category, setCategory] = useState("All");
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState("latest");
  const [selected, setSelected] = useState<Article | null>(null);
  const [saved, setSaved] = useState<number[]>([]);
  const [company, setCompany] = useState("");
  const [visibleCount, setVisibleCount] = useState(12);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [chatError, setChatError] = useState("");
  const [chatContext, setChatContext] = useState<Article | null>(null);

  async function loadNews() {
    setLoading(true);
    setError("");

    try {
      const result = await getArticles(100);
      setArticles(result.articles ?? []);
    } catch {
      setError("Unable to connect to the Synaptix backend.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadNews();

    try {
      const stored = JSON.parse(
        localStorage.getItem("synaptix-bookmarks") ?? "[]"
      );

      if (Array.isArray(stored)) {
        setSaved(stored.filter((id) => typeof id === "number"));
      }
    } catch {
      // Ignore invalid local storage.
    }
  }, []);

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

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();

    return articles
      .filter((article) => {
        if (activeNav === "Saved" && !saved.includes(article.id))
          return false;

        if (category !== "All" && article.category !== category)
          return false;

        if (company && !article.companies.includes(company))
          return false;

        return (
          !query ||
          [
            article.title,
            article.source,
            article.category,
            article.ai_summary,
            ...article.companies,
            ...article.technologies,
          ]
            .join(" ")
            .toLowerCase()
            .includes(query)
        );
      })
      .sort((a, b) =>
        sort === "impact"
          ? b.importance - a.importance ||
          timestamp(b.published_at) - timestamp(a.published_at)
          : timestamp(b.published_at) - timestamp(a.published_at)
      );
  }, [articles, activeNav, saved, category, company, search, sort]);

  const featured =
    activeNav === "Home" &&
      category === "All" &&
      !search &&
      !company
      ? filtered[0]
      : null;

  const feed = featured
    ? filtered.filter((a) => a.id !== featured.id)
    : filtered;

  function navigate(label: string) {
    setActiveNav(label);
    setSelected(null);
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
    setSelected(article);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function openAI(article?: Article) {
    navigate("AI Assistant");
    setChatContext(article ?? null);
    setQuestion("");
  }

  async function sendQuestion(text: string) {
    const value = text.trim();

    if (!value || asking) return;

    setAsking(true);
    setChatError("");
    setQuestion("");

    setMessages((old) => [
      ...old,
      { role: "user", content: value },
    ]);

    try {
      const context = chatContext
        ? `Regarding the article "${chatContext.title}": `
        : "";

      const result = await askTechAI(context + value);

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
    } catch {
      setChatError("Unable to generate an answer. Please retry.");
      setQuestion(value);
    } finally {
      setAsking(false);
    }
  }

  function NewsCard({
    article,
    featuredCard = false,
  }: {
    article: Article;
    featuredCard?: boolean;
  }) {
    return (
      <article
        className={`news-card ${featuredCard ? "featured-card" : ""}`}
      >
        <div className="card-meta">
          <span className="category-label">
            {article.category ?? "Technology"}
          </span>

          <button
            className="icon-button"
            aria-label={
              saved.includes(article.id)
                ? "Remove bookmark"
                : "Bookmark article"
            }
            onClick={() => toggleSaved(article.id)}
          >
            {saved.includes(article.id) ? "♥" : "♡"}
          </button>
        </div>

        <button
          className="card-headline"
          onClick={() => openArticle(article)}
        >
          {article.title}
        </button>

        <p className="card-summary">
          {article.ai_summary ?? article.beginner_explanation ??
            "Read the story for more information."}
        </p>

        <div className="card-tags">
          {article.companies.slice(0, 3).map((name) => (
            <button
              key={name}
              onClick={() => {
                navigate("Explore");
                setCompany(name);
              }}
            >
              {name}
            </button>
          ))}
        </div>

        <div className="card-footer">
          <span>
            {article.source} · {formatDate(article.published_at)}
          </span>

          <button onClick={() => openArticle(article)}>
            Read →
          </button>
        </div>
      </article>
    );
  }

  return (
    <main className="synaptix-app">
      <aside className="sidebar">
        <button className="brand" onClick={() => navigate("Home")}>
          <span className="brand-mark">S</span>
          <span>
            <strong>Synaptix</strong>
            <small>Intelligence. Connected.</small>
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
            <span className="brand-mark">S</span>
            Synaptix
          </button>

          <div className="global-search">
            <span>⌕</span>
            <input
              placeholder="Search news, companies, technologies..."
              value={search}
              onChange={(event) => {
                setActiveNav("Explore");
                setSelected(null);
                setCompany("");
                setCategory("All");
                setSearch(event.target.value);
                setVisibleCount(12);
              }}
            />
          </div>

          <button
            className="header-refresh"
            onClick={loadNews}
            disabled={loading}
          >
            ↻ <span>Refresh</span>
          </button>

          <span className="avatar">R</span>
        </header>

        <div className="workspace-content">
          {activeNav === "AI Assistant" ? (
            <section className="ai-workspace">
              <div className="ai-header">
                <div>
                  <span className="eyebrow">INTELLIGENCE ENGINE</span>
                  <h1>Synaptix AI</h1>
                  <p>Research technology with grounded answers.</p>
                </div>

                <button
                  className="secondary-button"
                  disabled={asking}
                  onClick={() => {
                    setMessages([]);
                    setChatContext(null);
                    setChatError("");
                    setQuestion("");
                  }}
                >
                  + New chat
                </button>
              </div>

              {chatContext && (
                <div className="context-bar">
                  <span>Article: {chatContext.title}</span>
                  <button onClick={() => setChatContext(null)}>×</button>
                </div>
              )}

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
                    <p>{message.content}</p>

                    {!!message.sources?.length && (
                      <div className="source-list">
                        <small>RETRIEVED SOURCES</small>
                        {message.sources.map((source) => (
                          <a
                            key={source.number}
                            href={source.url}
                            target="_blank"
                            rel="noopener noreferrer"
                          >
                            [{source.number}] {source.title} ↗
                          </a>
                        ))}
                      </div>
                    )}
                  </div>
                ))}

                {asking && (
                  <div className="thinking">
                    Searching articles and generating insights…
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
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                />
                <button disabled={asking || !question.trim()}>
                  ↑
                </button>
              </form>

              <p className="ai-disclaimer">
                AI answers may contain errors. Verify important claims
                using the original sources.
              </p>
            </section>
          ) : selected ? (
            <section className="reader">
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
                <button
                  className="primary-button"
                  onClick={() => openAI(selected)}
                >
                  ✳ Ask AI about this story
                </button>

                <button
                  className="secondary-button"
                  onClick={() => toggleSaved(selected.id)}
                >
                  {saved.includes(selected.id) ? "♥ Saved" : "♡ Save"}
                </button>
              </div>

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

              <a
                className="original-link"
                href={selected.url}
                target="_blank"
                rel="noopener noreferrer"
              >
                Read original article at {selected.source} ↗
              </a>
            </section>
          ) : (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">
                    TECHNOLOGY INTELLIGENCE
                  </span>
                  <h1>
                    {activeNav === "Home"
                      ? "Your daily intelligence."
                      : activeNav}
                  </h1>
                  <p>
                    {activeNav === "Home"
                      ? "Discover, understand and connect what matters."
                      : activeNav === "Saved"
                        ? "Your personal reading collection."
                        : activeNav === "Companies"
                          ? "Discover companies featured in our coverage."
                          : "Explore the world of technology."}
                  </p>
                </div>

                <button
                  className="primary-button"
                  onClick={() => openAI()}
                >
                  ✳ Ask Synaptix
                </button>
              </div>

              {loading ? (
                <div className="empty-state">Loading your briefing…</div>
              ) : error ? (
                <div className="empty-state">
                  <p>{error}</p>
                  <button className="primary-button" onClick={loadNews}>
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
                    <div className="category-tabs">
                      {categories.map((name) => (
                        <button
                          key={name}
                          className={category === name ? "active" : ""}
                          onClick={() => {
                            setCategory(name);
                            setVisibleCount(12);
                          }}
                        >
                          {name}
                        </button>
                      ))}
                    </div>

                    <select
                      value={sort}
                      onChange={(event) => setSort(event.target.value)}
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

                  <div className="dashboard">
                    <section className="feed">
                      {featured && (
                        <div className="featured-section">
                          <div className="section-heading">
                            <h2>Featured story</h2>
                            <span>EDITORIAL BRIEFING</span>
                          </div>
                          <NewsCard article={featured} featuredCard />
                        </div>
                      )}

                      <div className="section-heading">
                        <h2>
                          {activeNav === "Saved"
                            ? "Saved stories"
                            : "Latest developments"}
                        </h2>
                        <span>{filtered.length} STORIES</span>
                      </div>

                      <div className="news-grid">
                        {feed.slice(0, visibleCount).map((article) => (
                          <NewsCard key={article.id} article={article} />
                        ))}
                      </div>

                      {filtered.length === 0 && (
                        <div className="empty-state">
                          No matching articles found.
                        </div>
                      )}

                      {feed.length > visibleCount && (
                        <button
                          className="load-more"
                          onClick={() => setVisibleCount((n) => n + 12)}
                        >
                          Load more stories ↓
                        </button>
                      )}
                    </section>

                    <aside className="right-rail">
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
                          <button
                            className="rail-row"
                            key={name}
                            onClick={() => {
                              navigate("Explore");
                              setCategory(name);
                            }}
                          >
                            <span>{name}</span>
                            <small>{count}</small>
                          </button>
                        ))}
                      </section>

                      <section className="rail-card">
                        <div className="section-heading">
                          <h2>Featured companies</h2>
                        </div>

                        {companies.slice(0, 5).map(([name, count]) => (
                          <button
                            className="rail-row"
                            key={name}
                            onClick={() => {
                              navigate("Explore");
                              setCompany(name);
                            }}
                          >
                            <span>{name}</span>
                            <small>{count}</small>
                          </button>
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
