
"use client";

import { useState } from "react";

type Story = {
  id: number;
  category: string;
  source: string;
  time: string;
  title: string;
  summary: string;
  image: string;
  impact: string;
  takeaways: string[];
  why: string;
  companies: string[];
};

const stories: Story[] = [
  {
    id: 1,
    category: "ARTIFICIAL INTELLIGENCE",
    source: "Technology Briefing",
    time: "12 min ago",
    title:
      "The next generation of AI is changing how we interact with technology",
    summary:
      "Artificial intelligence is moving beyond simple question-and-answer systems. New models are becoming more capable of reasoning, understanding context, and completing complex tasks.",
    image:
      "https://images.unsplash.com/photo-1677442136019-21780ecad995?w=1400&q=85",
    impact: "High impact",
    takeaways: [
      "AI models are becoming more capable of multi-step reasoning.",
      "Businesses are integrating AI into everyday workflows.",
      "AI agents could automate increasingly complex tasks.",
    ],
    why:
      "This shift could change how businesses operate, how software is developed, and how people interact with computers.",
    companies: ["OpenAI", "Google", "Microsoft"],
  },
  {
    id: 2,
    category: "SEMICONDUCTORS",
    source: "Technology Briefing",
    time: "28 min ago",
    title:
      "The global race for advanced AI chips continues to accelerate",
    summary:
      "Demand for advanced processors is growing as technology companies expand their AI infrastructure and invest in next-generation computing.",
    image:
      "https://images.unsplash.com/photo-1518770660439-4636190af475?w=1400&q=85",
    impact: "High impact",
    takeaways: [
      "Demand for AI computing continues to increase.",
      "Advanced chips are essential for training large models.",
      "Semiconductor supply chains remain strategically important.",
    ],
    why:
      "The ability to design and manufacture advanced chips is becoming a major competitive advantage in the technology industry.",
    companies: ["NVIDIA", "TSMC", "AMD"],
  },
  {
    id: 3,
    category: "CLOUD COMPUTING",
    source: "Technology Briefing",
    time: "45 min ago",
    title: "Cloud computing is entering a new era of intelligent infrastructure",
    summary:
      "Technology companies are investing in cloud infrastructure designed to support increasingly demanding AI workloads and intelligent applications.",
    image:
      "https://images.unsplash.com/photo-1451187580459-43490279c0fa?w=1400&q=85",
    impact: "Medium impact",
    takeaways: [
      "AI workloads are increasing demand for computing infrastructure.",
      "Cloud providers are expanding specialized services.",
      "Efficient infrastructure is becoming a competitive advantage.",
    ],
    why:
      "The infrastructure powering AI will influence the cost, speed, and accessibility of future digital services.",
    companies: ["Amazon", "Google", "Microsoft"],
  },
];

const navigation = [
  { label: "Home", icon: "⌂" },
  { label: "Explore", icon: "⌕" },
  { label: "Companies", icon: "▦" },
  { label: "AI Assistant", icon: "✳" },
  { label: "Saved", icon: "♡" },
];

export default function Home() {
  const [activeStory, setActiveStory] = useState(0);
  const [savedStories, setSavedStories] = useState<number[]>([]);
  const [activeNav, setActiveNav] = useState("Home");
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [question, setQuestion] = useState("");

  const story = stories[activeStory];
  const isSaved = savedStories.includes(story.id);

  function nextStory() {
    setActiveStory((current) => (current + 1) % stories.length);
    setAssistantOpen(false);
  }

  function previousStory() {
    setActiveStory((current) =>
      current === 0 ? stories.length - 1 : current - 1
    );
    setAssistantOpen(false);
  }

  function toggleSaved() {
    setSavedStories((current) =>
      current.includes(story.id)
        ? current.filter((id) => id !== story.id)
        : [...current, story.id]
    );
  }

  return (
    <main className="rs-app">
      <aside className="desktop-sidebar">
        <a className="brand" href="#" aria-label="RS Insight home">
          <span className="brand-symbol">RS</span>
          <span className="brand-copy">
            <strong>RS Insight</strong>
            <small>Technology, explained.</small>
          </span>
        </a>

        <div className="sidebar-label">WORKSPACE</div>
        <nav className="side-navigation">
          {navigation.map((item) => (
            <button
              key={item.label}
              className={`side-link ${activeNav === item.label ? "selected" : ""}`}
              onClick={() => setActiveNav(item.label)}
            >
              <span className="nav-icon">{item.icon}</span>
              <span>{item.label}</span>
              {item.label === "Saved" && savedStories.length > 0 && (
                <span className="saved-count">{savedStories.length}</span>
              )}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-user">
            <div className="user-avatar">R</div>
            <div>
              <strong>My workspace</strong>
              <small>Personal edition</small>
            </div>
            <span className="user-more">···</span>
          </div>
        </div>
      </aside>

      <section className="main-panel">
        <header className="top-header">
          <div className="mobile-brand">
            <span className="brand-symbol">RS</span>
            <strong>RS Insight</strong>
          </div>

          <div className="desktop-breadcrumb">
            <span>Workspace</span>
            <span className="breadcrumb-divider">/</span>
            <strong>Daily briefing</strong>
          </div>

          <div className="header-actions">
            <span className="edition-status">
              <i />
              Daily briefing
            </span>
            <button
              className="header-save"
              onClick={toggleSaved}
              aria-label={isSaved ? "Remove bookmark" : "Save story"}
            >
              {isSaved ? "♥" : "♡"}
            </button>
            <div className="user-avatar header-avatar">R</div>
          </div>
        </header>

        <div className="page-content">
          <section className="welcome">
            <div>
              <div className="date-label">TUESDAY, NOVEMBER 3, 2026</div>
              <h1>Technology, explained.</h1>
              <p>
                A clearer perspective on the technology shaping our world.
              </p>
            </div>
            <div className="briefing-counter">
              <span>YOUR BRIEFING</span>
              <strong>
                {String(activeStory + 1).padStart(2, "0")}
                <small> / {String(stories.length).padStart(2, "0")}</small>
              </strong>
            </div>
          </section>

          <div className="dashboard-grid">
            <article className="article">
              <div className="article-meta">
                <span className="article-category">{story.category}</span>
                <span className="meta-separator">·</span>
                <span>{story.time}</span>
                <span className="meta-separator">·</span>
                <span>{story.source}</span>
              </div>

              <h2 className="article-title">{story.title}</h2>

              <div className="article-image-wrap">
                <img
                  className="article-image"
                  src={story.image}
                  alt="Technology story"
                />
                <span className="impact-pill">{story.impact}</span>
                <span className="image-counter">
                  {String(activeStory + 1).padStart(2, "0")} /{" "}
                  {String(stories.length).padStart(2, "0")}
                </span>
              </div>

              <div className="article-toolbar">
                <button
                  className={`text-action ${isSaved ? "is-saved" : ""}`}
                  onClick={toggleSaved}
                >
                  {isSaved ? "♥ Saved" : "♡ Save story"}
                </button>
                <div className="story-controls">
                  <button onClick={previousStory} aria-label="Previous story">
                    ←
                  </button>
                  <button onClick={nextStory} aria-label="Next story">
                    →
                  </button>
                </div>
              </div>

              <section className="article-section summary-block">
                <div className="section-kicker">
                  <span className="section-sparkle">✳</span>
                  <span>THE BIG PICTURE</span>
                  <span className="ai-chip">AI SUMMARY</span>
                </div>
                <p className="article-paragraph">{story.summary}</p>
              </section>

              <section className="article-section">
                <h3 className="section-title">Key takeaways</h3>
                <div className="takeaways">
                  {story.takeaways.map((item, index) => (
                    <div className="takeaway" key={item}>
                      <span className="takeaway-index">
                        {String(index + 1).padStart(2, "0")}
                      </span>
                      <p>{item}</p>
                    </div>
                  ))}
                </div>
              </section>

              <section className="article-section">
                <h3 className="section-title">Why it matters</h3>
                <p className="article-paragraph">{story.why}</p>
              </section>

              <section className="article-section company-section">
                <h3 className="section-title">Companies in this story</h3>
                <div className="company-tags">
                  {story.companies.map((company) => (
                    <span key={company}>{company}</span>
                  ))}
                </div>
              </section>

              <div className="article-footer-actions">
                <button
                  className="ask-ai-button"
                  onClick={() => setAssistantOpen(!assistantOpen)}
                >
                  <span>✳</span>
                  Ask AI about this story
                  <span className="ask-arrow">↗</span>
                </button>
                <button className="next-article-button" onClick={nextStory}>
                  Next story <span>→</span>
                </button>
              </div>

              {assistantOpen && (
                <section className="assistant-panel">
                  <div className="assistant-heading">
                    <span className="assistant-icon">✳</span>
                    <div>
                      <strong>RS AI Assistant</strong>
                      <small>Explore this story in more depth</small>
                    </div>
                    <button
                      onClick={() => setAssistantOpen(false)}
                      aria-label="Close assistant"
                    >
                      ×
                    </button>
                  </div>
                  <form
                    className="assistant-form"
                    onSubmit={(event) => {
                      event.preventDefault();
                      if (question.trim()) {
                        alert(
                          "The AI assistant will be connected to your RAG backend in the next integration step."
                        );
                        setQuestion("");
                      }
                    }}
                  >
                    <input
                      value={question}
                      onChange={(event) => setQuestion(event.target.value)}
                      placeholder="Ask a question about this article..."
                    />
                    <button type="submit" aria-label="Send question">
                      ↑
                    </button>
                  </form>
                  <small className="assistant-note">
                    Article context will be included when the AI backend is
                    connected.
                  </small>
                </section>
              )}
            </article>

            <aside className="insight-rail">
              <section className="rail-card briefing-card">
                <div className="rail-heading">
                  <h3>Today&apos;s briefing</h3>
                  <span>✳</span>
                </div>
                <p>Your technology intelligence, in one place.</p>
                <div className="rail-stat">
                  <strong>{String(stories.length).padStart(2, "0")}</strong>
                  <span>Featured stories</span>
                </div>
                <div className="rail-stat">
                  <strong>05</strong>
                  <span>Trending topics</span>
                </div>
              </section>

              <section className="rail-card">
                <div className="rail-heading">
                  <h3>Trending topics</h3>
                  <button onClick={() => setActiveNav("Explore")}>
                    Explore
                  </button>
                </div>
                {[
                  ["01", "Artificial Intelligence"],
                  ["02", "Semiconductors"],
                  ["03", "Cloud computing"],
                  ["04", "Robotics"],
                  ["05", "Cybersecurity"],
                ].map(([number, name]) => (
                  <div className="topic-row" key={number}>
                    <span>{number}</span>
                    <strong>{name}</strong>
                    <span>↗</span>
                  </div>
                ))}
              </section>

              <section className="principle-card">
                <span>“</span>
                <p>
                  Understanding technology is more valuable than simply
                  following it.
                </p>
                <small>THE RS INSIGHT PRINCIPLE</small>
              </section>
            </aside>
          </div>

          <footer className="desktop-footer">
            <span>© 2026 RS Insight</span>
            <span>Technology, explained.</span>
          </footer>
        </div>
      </section>

      <nav className="mobile-navigation">
        {[
          ["Home", "⌂"],
          ["Explore", "⌕"],
          ["AI Assistant", "✳"],
          ["Saved", "♡"],
        ].map(([label, icon]) => (
          <button
            key={label}
            className={activeNav === label ? "mobile-nav-active" : ""}
            onClick={() => {
              setActiveNav(label);
              if (label === "AI Assistant") setAssistantOpen(true);
            }}
          >
            <span>{icon}</span>
            <small>{label}</small>
          </button>
        ))}
      </nav>
    </main>
  );
}
