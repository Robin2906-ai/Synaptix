import { safeLink } from "./ArticlePreview";
import type { Article } from "../lib/api";

interface NewsCardProps { article: Article; }

function sourceInitials(source: string) { return source.split(" ").map((word) => word[0]).join("").slice(0, 2).toUpperCase(); }

export default function NewsCard({ article }: NewsCardProps) {
  return (
    <article className="group overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition hover:-translate-y-0.5 hover:shadow-md">
      <div className="flex min-h-[265px] flex-col sm:flex-row">
        <div className="relative flex min-h-36 shrink-0 items-end overflow-hidden bg-[linear-gradient(145deg,#0f3d70,#2563eb_56%,#93c5fd)] p-5 sm:min-h-full sm:w-48"><div className="absolute inset-0 bg-[radial-gradient(circle_at_75%_20%,rgba(255,255,255,.55),transparent_18%),radial-gradient(circle_at_26%_75%,rgba(15,23,42,.65),transparent_32%)]" /><span className="relative rounded-full border border-white/30 bg-slate-950/25 px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider text-white">{article.category || "Technology"}</span></div>
        <div className="flex min-w-0 flex-1 flex-col p-5 sm:p-6"><div className="flex items-center gap-2 text-xs text-slate-500"><span className="flex h-6 w-6 items-center justify-center rounded-md bg-slate-100 text-[10px] font-bold text-slate-700">{sourceInitials(article.source)}</span><span className="font-semibold text-slate-700">{article.source}</span><span>•</span><span>Importance {article.importance}/10</span></div><h2 className="mt-4 text-xl font-bold leading-7 tracking-tight text-slate-950 transition group-hover:text-blue-700">{article.title}</h2><p className="mt-3 line-clamp-3 text-sm leading-6 text-slate-600">{article.ai_summary || article.beginner_explanation || "Open the source to read this story."}</p>{article.why_it_matters && <p className="mt-3 border-l-2 border-blue-500 pl-3 text-sm leading-5 text-slate-500"><span className="font-semibold text-slate-700">Why it matters: </span>{article.why_it_matters}</p>}<div className="mt-auto flex items-end justify-between gap-4 pt-5"><div className="flex flex-wrap gap-1.5">{article.companies.slice(0, 3).map((company) => <span key={company} className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-600">{company}</span>)}</div><a href={safeLink(article.url) ?? undefined} target="_blank" rel="noopener noreferrer" className="shrink-0 text-sm font-bold text-blue-600 hover:text-blue-800">Read full story ↗</a></div></div>
      </div>
    </article>
  );
}
