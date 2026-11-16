"use client";

import { useEffect, useMemo, useState } from "react";
import ChatBox from "@/components/ChatBox";
import Navbar from "@/components/Navbar";
import NewsCard from "@/components/NewsCard";
import { getArticles, type Article } from "@/lib/api";

const filters = ["All", "AI", "Startups", "Big Tech", "Semiconductors", "Cybersecurity", "Cloud", "Fintech", "Space"];

function matchesFilter(article: Article, filter: string) {
  if (filter === "All") return true;
  return [article.category, ...article.companies, ...article.technologies]
    .filter(Boolean).join(" ").toLowerCase().includes(filter.toLowerCase());
}

export default function Dashboard() {
  const [articles, setArticles] = useState<Article[]>([]);
  const [total, setTotal] = useState(0);
  const [filter, setFilter] = useState("All");
  const [query, setQuery] = useState("");
  const [selectedText, setSelectedText] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadArticles() {
    setLoading(true); setError("");
    try {
      const data = await getArticles(50);
      setArticles(data.articles); setTotal(data.count);
    } catch { setError("The news service is unavailable. Start the FastAPI backend on port 8000, then refresh.");
    } finally { setLoading(false); }
  }

  useEffect(() => {
    let active = true;
    getArticles(50).then((data) => {
      if (active) { setArticles(data.articles); setTotal(data.count); }
    }).catch(() => {
      if (active) setError("The news service is unavailable. Start the FastAPI backend on port 8000, then refresh.");
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const visibleArticles = useMemo(() => {
    const search = query.trim().toLowerCase();
    return articles.filter((article) => {
      const text = [article.title, article.source, article.category, article.ai_summary].filter(Boolean).join(" ").toLowerCase();
      return matchesFilter(article, filter) && (!search || text.includes(search));
    });
  }, [articles, filter, query]);

  function captureSelection() {
    const selection = window.getSelection()?.toString().trim() ?? "";
    if (selection.length >= 12) setSelectedText(selection.slice(0, 1400));
  }

  return (
    <div className="min-h-screen bg-[#e9e7e0] text-[#141414]">
      <Navbar />
      <div className="mx-auto max-w-[1480px] px-4 py-5 sm:px-6 lg:px-8">
        <div className="grid gap-6 xl:grid-cols-[190px_minmax(0,760px)_330px]">
          <aside className="hidden xl:block"><div className="sticky top-6 border-r border-black/15 pr-5"><p className="pb-4 text-[10px] font-bold uppercase tracking-[0.22em] text-black/45">My signals</p>{filters.map((item) => <button key={item} onClick={() => setFilter(item)} className={`mb-1 flex w-full items-center px-1 py-2.5 text-left text-sm font-semibold transition ${filter === item ? "text-[#ef3e2f]" : "text-black/55 hover:text-black"}`}><span className={`mr-3 h-1.5 w-1.5 rounded-full ${filter === item ? "bg-[#ef3e2f]" : "bg-black/20"}`} />{item}</button>)}<div className="mt-7 border-t border-black/15 pt-4 text-xs leading-5 text-black/45">Select a passage while you read. TechPulse will keep it in context for your next question.</div></div></aside>
          <main id="top-stories" className="min-w-0" onMouseUp={captureSelection}>
            <header className="mb-5 border-b-2 border-black pb-5"><div className="flex flex-wrap items-end justify-between gap-4"><div><p className="text-[10px] font-bold uppercase tracking-[0.24em] text-[#ef3e2f]">Signal desk / {filter}</p><h1 className="editorial-title mt-2 text-4xl leading-none sm:text-5xl">The essential<br />technology read.</h1></div><button onClick={() => void loadArticles()} className="border border-black bg-transparent px-3 py-2 text-xs font-bold uppercase tracking-wider transition hover:bg-black hover:text-white">{loading ? "Updating…" : "Refresh"}</button></div><p className="mt-5 max-w-lg text-sm leading-6 text-black/55">Short, sharp reporting from the feeds you follow — with the context to understand why it matters.</p></header>
            <div className="mb-5 flex items-center gap-3 border-b border-black/15 pb-4"><span className="font-mono text-xs text-black/45">{String(visibleArticles.length).padStart(2, "0")} STORIES</span><label className="block flex-1"><span className="sr-only">Search stories</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search the brief" className="w-full border-0 bg-transparent px-0 py-1 text-sm text-black outline-none placeholder:text-black/35" /></label><span className="hidden text-xs text-black/35 sm:block">⌘ K</span></div>
            <div className="mb-5 flex gap-2 overflow-x-auto pb-1 xl:hidden">{filters.map((item) => <button key={item} onClick={() => setFilter(item)} className={`whitespace-nowrap border-b-2 px-1 py-2 text-sm font-semibold ${filter === item ? "border-[#ef3e2f] text-[#ef3e2f]" : "border-transparent text-black/50"}`}>{item}</button>)}</div>
            {selectedText && <div className="mb-4 flex items-center justify-between gap-3 border border-black bg-[#ffe76a] px-4 py-3 text-sm"><p className="min-w-0 truncate"><span className="font-bold">Passage captured.</span> Ask TechPulse to unpack it.</p><a href="#ai" className="shrink-0 bg-black px-3 py-1.5 text-xs font-bold text-white">Ask AI ↗</a></div>}
            {error ? <div className="border border-[#ef3e2f] bg-[#fff0ed] p-6 text-sm">{error}</div> : loading ? <div className="space-y-4">{[1, 2, 3].map((item) => <div key={item} className="h-64 animate-pulse bg-black/10" />)}</div> : visibleArticles.length ? <section className="space-y-5">{visibleArticles.map((article, index) => <NewsCard key={article.id} article={article} index={index} />)}</section> : <div className="border border-black bg-white p-10 text-center"><h2 className="editorial-title text-2xl">Nothing in this signal.</h2><p className="mt-2 text-sm text-black/50">Try another topic or search term.</p></div>}
          </main>
          <aside id="ai" className="xl:sticky xl:top-6 xl:self-start"><section className="bg-[#151515] p-5 text-white"><div className="flex items-center gap-3"><div className="flex h-9 w-9 items-center justify-center bg-[#ef3e2f] text-lg">✦</div><div><p className="font-bold">TechPulse AI</p><p className="text-xs text-white/45">Reader companion</p></div></div><p className="mt-4 text-sm leading-6 text-white/65">Highlight a sentence in the brief and ask for the background, stakes, or a plain-English explanation.</p><ChatBox selectedText={selectedText} onClearSelection={() => setSelectedText("")} /></section><section className="mt-4 border-t border-black pt-4 text-sm text-black/55"><p className="font-bold text-black">{total} signals in your feed</p><p className="mt-1 leading-6">Built for scanning first — digging deeper only when the story earns your attention.</p></section></aside>
        </div>
      </div>
    </div>
  );
}
