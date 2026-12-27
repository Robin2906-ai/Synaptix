"use client";

import {useEffect, useRef, useState} from "react";
import {fetchOriginal, type Article} from "../lib/api";
import {safeLink} from "./ArticlePreview";

type Passage = { publisher: string; excerpt: string };

export default function OriginalSource({article, sample, compact=false}: {article: Article; sample: boolean; compact?: boolean}) {
  const href = safeLink(article.url);
  const [passage, setPassage] = useState<Passage | null>(null);
  const [state, setState] = useState<"idle"|"loading"|"missing"|"busy"|"failed">("idle");
  const pending = useRef<AbortController | null>(null);
  useEffect(() => () => pending.current?.abort(), []);

  async function load() {
    if (sample || !href || pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    setState("loading");
    const timeout = window.setTimeout(() => controller.abort(), 13000);
    try {
      const result = await fetchOriginal(article.id, controller.signal);
      if (controller.signal.aborted) return;
      setPassage(result);
      setState(result ? "idle" : "missing");
    } catch (error) {
      setState(error instanceof Error && error.message === "busy" ? "busy" : "failed");
    } finally {
      clearTimeout(timeout);
      pending.current = null;
    }
  }

  if (sample && !article.samplePassage && compact) return null;
  if (!sample && !href && compact) return null;

  return <section className="source-note" aria-label={compact ? `Source for ${article.title}` : "Original source"}>
    {!compact && <h2>Original source</h2>}
    {sample ? article.samplePassage ?
      <details>
        <summary>Show sample excerpt</summary>
        <figure><blockquote>“{article.samplePassage}”</blockquote><figcaption>Illustrative text for the sample edition</figcaption></figure>
      </details> : <p>This sample story has no publisher page.</p>
    : !href ? <p>No publisher link was provided.</p> : <>
      <div aria-live="polite">
        {passage ? <figure><blockquote>“{passage.excerpt}”</blockquote><figcaption>From {passage.publisher} · Publisher excerpt</figcaption></figure>
          : state === "missing" ? <p>No excerpt is available. You can read the story on the publisher’s site.</p>
          : state === "busy" ? <p>Source requests are busy. Try again in a minute.</p>
          : state === "failed" ? <p>The publisher couldn’t be reached. Try again or open the original.</p> : null}
      </div>
      <div className="source-links">
        {!passage && state !== "missing" && <button type="button" className="secondary-button" disabled={state==="loading"} onClick={load}>
          {state==="loading" ? "Fetching excerpt…" : "Fetch original excerpt"}
        </button>}
        <a className="original-link" href={href} target="_blank" rel="noopener noreferrer">Read original article at {new URL(href).hostname.replace(/^www\./,"")} ↗</a>
      </div>
    </>}
  </section>;
}
