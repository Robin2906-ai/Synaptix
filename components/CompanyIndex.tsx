"use client";

import {useEffect, useState} from "react";
import { readTime } from "../lib/readTime";
import type {Article} from "../lib/api";
import Ink from "./Ink";
import ArticleImage from "./ArticleImage";

// Local marks keep browsing independent of third-party logo services.
function Mark({name}: {name: string}) {
  const key = name.toLowerCase();
  const marks: Record<string, React.ReactNode> = {
    google: <svg viewBox="0 0 24 24"><path fill="#4285F4" d="M22.6 12.25c0-.76-.07-1.48-.2-2.18H12v4.13h5.94a5.1 5.1 0 0 1-2.2 3.34l3.56 2.77a10.7 10.7 0 0 0 3.3-8.06Z"/><path fill="#34A853" d="M12 23c2.97 0 5.45-.98 7.3-2.69l-3.56-2.77c-1 .67-2.27 1.06-3.74 1.06a6.62 6.62 0 0 1-6.21-4.54L2.1 16.9A11 11 0 0 0 12 23Z"/><path fill="#FBBC05" d="M5.79 14.06a6.6 6.6 0 0 1 0-4.12L2.1 7.1a11 11 0 0 0 0 9.8Z"/><path fill="#EA4335" d="M12 5.4c1.62 0 3.07.56 4.21 1.64l3.16-3.16A10.7 10.7 0 0 0 12 1a11 11 0 0 0-9.9 6.1l3.69 2.84A6.62 6.62 0 0 1 12 5.4Z"/></svg>,
    nasa: <b className="nasa">NASA</b>,
    nvidia: <svg viewBox="0 0 36 26" fill="#76b900"><path d="M14 1h22v24H14v-3C6 21 2 15 0 12c4-5 8-7 14-7zm0 6C9 7 5 10 3 12c2 4 6 7 11 8v-2c-4-1-6-3-8-6 2-2 4-3 8-4zm0 3c-2 0-4 1-5 2 1 2 3 3 5 4zm0-5v2c6-.5 11 3 13 5l-3 3 7 4c-6 4-12 5-17 3v-2c5 1 9 0 12-1l-3-2c-3 2-6 2-9 1v-2c3 1 5 0 7-2l-5-4h-2V8c3-1 7 1 10 4l5-3c-5-3-9-5-15-4" fillRule="evenodd"/></svg>,
    apple: <svg viewBox="0 0 24 24" fill="currentColor"><path d="M17 0c0 3-2 5-5 5.4C12 3 14.1.5 17 0ZM21 8a6 6 0 0 0-4 5c0 2.6 2 4.3 4.4 5-1.4 3.2-3.3 6-5.3 6-1.3 0-2.4-1-4-1s-2.8 1-4 1C4.8 24 1.7 17.4 1.7 12.8c0-4 2.7-7 6.2-7 1.6 0 3.2 1.1 4.3 1.1 1 0 2.7-1.1 4.6-1.1 1.8 0 3.2.7 4.2 2.2Z"/></svg>,
    github: <svg viewBox="0 0 32 32" fill="currentColor"><path d="M16 1A15 15 0 0 0 11 30v-4c-4 1-5-1-6-3l-2-2c2-1 3 1 4 2s3 1 4 0l1-2c-8-1-9-9-6-12l.2-4c2 0 4 1 5 2q5-1 10 0c1-1 3-2 5-2l-.2 4c3 3 2 11-6 12 1 1 1 2 1 4v5A15 15 0 0 0 16 1Z"/></svg>,
    samsung: <b className="samsung">SAMSUNG</b>,
    openai: <svg viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="2.2">{[0,60,120,180,240,300].map(a=><path key={a} transform={`rotate(${a} 16 16)`} d="M12 18V7a7 7 0 0 1 13 3L16 5"/>)}</svg>,
    microsoft: <svg viewBox="0 0 22 22">{["#f25022","#7fba00","#00a4ef","#ffb900"].map((fill,i)=><rect key={fill} x={i%2*12} y={Math.floor(i/2)*12} width="10" height="10" fill={fill}/>)}</svg>,
  };
  return <span className="firm-mark" aria-hidden="true">{Object.hasOwn(marks,key) ? marks[key] : name.slice(0,2).toUpperCase()}</span>;
}

export default function CompanyIndex({companies, articles, sample, onSelect, reference, open}: {
  companies: [string,number][]; articles: Article[]; sample: boolean;
  open:(article:Article)=>void; onSelect:(name:string)=>void; reference:(article:Article)=>string;
}) {
  const storage = sample ? "synaptix-demo-following" : "synaptix-following";
  const [following, setFollowing] = useState<string[]>([]);
  const [only, setOnly] = useState(false);
  const [blocked,setBlocked] = useState(false);
  const [query, setQuery] = useState("");
  useEffect(() => {
    function restore() {
      try {
        const data = JSON.parse(localStorage.getItem(storage) || "[]");
        if(Array.isArray(data)) setFollowing(data.filter(n => typeof n === "string"));
      } catch {setBlocked(true);}
    }
    const timer = setTimeout(restore,0);
    const sync = (e: StorageEvent) => {if(e.key === storage || !e.key) restore();};
    window.addEventListener("storage",sync);
    return () => {clearTimeout(timer);window.removeEventListener("storage",sync);};
  },[storage]);
  function follow(name:string) {
    const next = following.includes(name) ? following.filter(n=>n!==name) : [...following,name];
    setFollowing(next);
    try {localStorage.setItem(storage, JSON.stringify(next));setBlocked(false);} catch {setBlocked(true);}
  }
  const visible = companies.filter(([name]) => (!only || following.includes(name)) && name.toLowerCase().includes(query.trim().toLowerCase()));
  const names = new Set(visible.map(([name])=>name));
  const recent = articles.filter(a=>a.companies.some(c=>names.has(c)))
    .sort((a,b)=>(Date.parse(b.published_at||"")||0)-(Date.parse(a.published_at||"")||0));
  const lead = recent[0];
  return <section className="company-grid firm-index" aria-label="Company directory">
    <div className="firm-controls">
      <button aria-pressed={!only} onClick={()=>setOnly(false)}>All companies</button>
      <button aria-pressed={only} onClick={()=>setOnly(true)}>Following ({companies.filter(([name])=>following.includes(name)).length})</button>
      <label><Ink name="search" size={16}/><input aria-label="Find a company" placeholder="Find a company" value={query} onChange={e=>setQuery(e.target.value)}/></label>
    </div>
    {blocked && <small role="status">Storage is unavailable. Follows may only last for this visit.</small>}
    {lead && <button className="company-feature" onClick={()=>open(lead)}>
      <ArticleImage article={lead} className="card-photo" priority/>
      <span>
        <small>{only?"From your watchlist":"In focus"} · {lead.companies.filter(c=>names.has(c)).slice(0,2).join(" + ")}</small>
        <strong>{lead.title}</strong>
        <span>{lead.source} · {reference(lead)} · {readTime(lead)} <Ink name="arrow" size={16}/></span>
      </span>
    </button>}
    {visible.map(([name,count])=>{
      const matches = articles.filter(a=>a.companies.includes(name)).sort((a,b)=>(Date.parse(b.published_at||"")||0)-(Date.parse(a.published_at||"")||0));
      const first=matches[0];
      const active=following.includes(name);
      return <div key={name} className="firm-row">
        <button className="company-card" aria-label={`Explore ${name} · ${count} ${count===1?"story":"stories"}`} onClick={()=>onSelect(name)}>
          <Mark name={name}/>
          <span className="firm-description">
            <strong>{name}<Ink name="open" size={14}/></strong>
            <small>{count} {count===1?"story":"stories"} · {reference(first)}</small>
            <span>{first.title}</span>
          </span>
          <span className="firm-subject">{first.category}</span>
        </button>
        <button className="follow" aria-pressed={active} aria-label={`Follow ${name}`} onClick={()=>follow(name)}>{active?"✓ Following":"+ Follow"}</button>
      </div>;
    })}
    {!visible.length && <div className="empty-state">{query ? "No matching companies." : only ? "Follow a company to see it here." : "No companies in this edition yet."}</div>}
    <small>Following is saved on this device. Counts reflect this edition.</small>
  </section>;
}
