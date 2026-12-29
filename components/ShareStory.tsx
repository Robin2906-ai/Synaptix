"use client";

import { useEffect, useState } from "react";
import type { Article } from "../lib/api";
import { storyPath } from "../lib/site";
import Ink from "./Ink";

export default function ShareStory({ article }: { article: Article }) {
  const [result, setResult] = useState("");

  useEffect(() => {
    if (!result) return;
    const timer = window.setTimeout(() => setResult(""), 4000);
    return () => window.clearTimeout(timer);
  }, [result]);

  async function share() {
    const url = window.location.origin + storyPath(article.id);
    // Phones get the system share sheet. Elsewhere, copying a link is quicker.
    if (navigator.share && window.matchMedia("(pointer: coarse)").matches) {
      try { await navigator.share({ title: article.title, url }); return; }
      catch (error) { if (error instanceof DOMException && error.name === "AbortError") return; }
    }
    try { await navigator.clipboard.writeText(url); setResult("Link copied"); }
    catch { setResult("Copy the link from the address bar"); }
  }

  return <>
    <button type="button" className="secondary-button icon-action" aria-label="Share" title="Share" onClick={() => void share()}>
      <Ink name="share" size={19} />
    </button>
    <span className="action-note" role="status">{result}</span>
  </>;
}
