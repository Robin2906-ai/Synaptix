"use client";

import {createContext, useContext, useEffect, useRef} from "react";
import type {Article} from "../lib/api";
import {suitablePrints} from "../lib/storyPrints";

/** Illustrations chosen for the page, so that neighbouring stories differ. */
export const StoryPrints = createContext<Map<number, number>>(new Map());

export default function StoryArt({article, large}: {article: Article; large: boolean}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const print = useContext(StoryPrints).get(article.id) ?? suitablePrints(article)[0];
  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const image = new Image();
    image.onload = () => {
      const ctx = node.getContext("2d");
      if (!ctx) return;
      const size = large ? 502 : Math.min(502, Math.max(164, node.clientWidth * 2));
      node.width = node.height = size;
      ctx.drawImage(image, 0, 0, size, size);
    };
    const load = () => {image.src = "/editorial/print-" + print + ".webp";};
    let observer: IntersectionObserver | undefined;
    if (large || !("IntersectionObserver" in window)) load();
    else {
      observer = new IntersectionObserver(entries => {
        // Several changes can arrive at once. The first may still say "not in view".
        if (entries.some(entry => entry.isIntersecting)) { load(); observer?.disconnect(); }
      }, {rootMargin:"220px"});
      observer.observe(node);
    }
    return () => {image.onload = null; observer?.disconnect();};
  }, [large, print]);
  return <canvas data-subject={print} aria-hidden="true" ref={ref} className="story-print" />;
}
