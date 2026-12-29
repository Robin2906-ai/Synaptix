"use client";

import {useEffect, useRef} from "react";
import OriginalSource from "./OriginalSource";
import { readTime } from "../lib/readTime";
import type {Article} from "../lib/api";

export default function ReadingTools({article,articles,open,sample}:{
  sample:boolean; article:Article; articles:Article[]; open:(article:Article)=>void;
}) {
  const bar=useRef<HTMLSpanElement>(null);
  useEffect(()=>{
    const el=bar.current;
    const reader=el?.closest(".reader");
    if (!el || !reader) return;
    function update(){
      if (!reader || !el) return;
      const rect=reader.getBoundingClientRect();
      const distance=rect.height-window.innerHeight;
      const progress=distance<=0?1:Math.min(1,Math.max(0,-rect.top/distance));
      el.style.transform="scaleX("+progress+")";
    }
    const observer=new ResizeObserver(update);
    observer.observe(reader);
    window.addEventListener("scroll",update,{passive:true});
    window.addEventListener("resize",update);
    update();
    return ()=>{observer.disconnect();window.removeEventListener("scroll",update);window.removeEventListener("resize",update);};
  },[article.id]);
  const related=articles.filter(a=>a.id!==article.id && (a.companies.some(c=>article.companies.includes(c)) ||
    (article.category && a.category===article.category))).sort((a,b)=>(Date.parse(b.published_at||"")||0)-(Date.parse(a.published_at||"")||0)).slice(0,6);
  return <>
    <span ref={bar} className="read-progress" aria-hidden="true"/>
    {related.length>0 && <details key={article.id} className="related-stories" open>
      <summary>Related coverage ({related.length})</summary>
      {related.map(a=>{
        return <div key={a.id} className="related-row">
          <button onClick={()=>open(a)}>
            <small>{a.source} · {a.companies.find(c=>article.companies.includes(c)) || a.category} · {readTime(a)}</small>
            <strong>{a.title} ↗</strong>
            <span>{a.ai_summary}</span>
          </button>
          <OriginalSource article={a} sample={sample} compact/>
        </div>;
      })}
    </details>}
  </>;
}
