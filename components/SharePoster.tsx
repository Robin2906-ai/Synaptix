"use client";

import { useEffect, useRef, useState } from "react";
import type { Article } from "../lib/api";
import { drawPoster } from "../lib/posterImage";
import { storyPath } from "../lib/site";
import Ink from "./Ink";

function fileName(title: string) {
  return `synaptix-${title.toLowerCase().replace(/[^a-z0-9]+/g, "-").slice(0, 50).replace(/^-|-$/g, "") || "story"}.png`;
}

/** Make a picture of the story to post or send. It is drawn on this device and uploaded nowhere. */
export default function SharePoster({ article, print }: { article: Article; print: number }) {
  const [shown, setShown] = useState(false);
  return <>
    <button type="button" className="secondary-button poster-button" onClick={() => setShown(true)}>Make a poster</button>
    {shown && <PosterDialog article={article} print={print} close={() => setShown(false)} />}
  </>;
}

function PosterDialog({ article, print, close }: { article: Article; print: number; close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [note, setNote] = useState("Drawing your poster…");

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);

  useEffect(() => {
    const target = canvas.current;
    if (!target) return;
    let active = true;
    drawPoster(target, article, print).then(() => target.toBlob(blob => {
      if (!active) return;
      if (!blob) { setNote("The poster could not be saved."); return; }
      setFile(new File([blob], fileName(article.title), { type: "image/png" }));
      setNote("");
    }, "image/png")).catch(() => { if (active) setNote("The poster could not be drawn. Please try again."); });
    return () => { active = false; };
  }, [article, print]);

  function save() {
    if (!file) return;
    const url = URL.createObjectURL(file);
    const link = document.createElement("a");
    link.href = url;
    link.download = file.name;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 10_000);
    setNote("Poster saved");
  }
  async function share() {
    if (!file) return;
    try { await navigator.share({ files: [file], title: article.title, url: window.location.origin + storyPath(article.id) }); }
    catch (error) { if (!(error instanceof DOMException && error.name === "AbortError")) setNote("Sharing did not work. Save the poster instead."); }
  }
  const sharing = file && typeof navigator.canShare === "function" && navigator.canShare({ files: [file] });

  return <dialog ref={dialog} className="poster-dialog" aria-label="Story poster"
    onClick={event => { if (event.target === event.currentTarget) event.currentTarget.close(); }}
    onClose={event => { if (event.target === event.currentTarget && !event.currentTarget.open) close(); }}>
    <div className="poster-sheet">
      <canvas ref={canvas} role="img" aria-label={`Poster: ${article.title}`} data-ready={!!file} width={1080} height={1350} />
      <div className="poster-dialog-actions">
        {sharing && <button type="button" className="primary-button" onClick={() => void share()}><Ink name="share" size={17} /> Share</button>}
        <button type="button" className={sharing ? "secondary-button" : "primary-button"} disabled={!file} onClick={save}>Save picture</button>
        <button type="button" className="secondary-button" onClick={() => dialog.current?.close()}>Close</button>
        <span role="status">{note}</span>
      </div>
    </div>
  </dialog>;
}
