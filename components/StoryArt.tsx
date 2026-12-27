"use client";

import {useEffect, useRef} from "react";
import type {Article} from "../lib/api";

// These are decorative, locally bundled editorial prints, never source photographs.
function subject(article: Article) {
  const section = article.category ?? "";
  const title = article.title;
  if (/space|astro/i.test(section)) return /solar|sun|storm/i.test(title) ? 1 : 9;
  if (/robot|automat/i.test(section)) return 5;
  if (/energy|climate/i.test(section)) return 6;
  if (/consumer|mobile/i.test(section)) return 8;
  if (/security|privacy/i.test(section)) return 4;
  if (/chip|hardware|semiconductor/i.test(section)) return 2;
  if (/open source|network|internet/i.test(section)) return 7;
  if (/program|develop|software/i.test(section)) return /editor|terminal|test/i.test(title) ? 3 : 11;
  if (/artificial|machine learning|\bai\b/i.test(section))
    return /gpu|processor|chip/i.test(title) ? 2 : /vision|eye|image|chat/i.test(title) ? 10 : 0;
  return 7;
}

export default function StoryArt({article, large}: {article: Article; large: boolean}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const print = subject(article);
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
      observer = new IntersectionObserver(([entry]) => {
        if (entry.isIntersecting) { load(); observer?.disconnect(); }
      }, {rootMargin:"220px"});
      observer.observe(node);
    }
    return () => {image.onload = null; observer?.disconnect();};
  }, [large, print]);
  return <canvas data-subject={print} aria-hidden="true" ref={ref} className="story-print" />;
}
