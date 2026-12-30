"use client";

import { useContext } from "react";
import type { Article } from "../lib/api";
import { canMirror, posterArt } from "../lib/posters";
import { suitablePrints } from "../lib/storyPrints";
import { StoryPrints } from "./StoryArt";

/** The illustration number chosen for a story on this page. */
export function useStoryPrint() {
  const prints = useContext(StoryPrints);
  return (article: Article) => prints.get(article.id) ?? suitablePrints(article)[0];
}

/** Our own cut-out illustration. It is decoration, never the publisher's photograph. */
export default function PosterArt({ article, print, left = false, eager = false, className = "" }: {
  article: Article; print: number; left?: boolean; eager?: boolean; className?: string;
}) {
  return <div className={`poster-art ${className}`} data-left={left} data-print={print} data-story-art={article.id} aria-hidden="true">
    <picture>
      <source media="(max-width: 760px)" srcSet={posterArt(print, true)} />
      <img src={posterArt(print)} alt="" width={1100} height={1100} decoding="async" draggable={false}
        loading={eager ? "eager" : "lazy"} fetchPriority={eager ? "high" : "auto"}
        data-mirror={left && canMirror(print)} />
    </picture>
  </div>;
}
