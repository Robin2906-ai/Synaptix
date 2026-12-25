"use client";

import { useEffect, useRef } from "react";
import type { Article } from "../lib/api";

// A deterministic optical print for stories without a usable publisher image.
// Only draw on entry. The featured print moves on the compositor, never in a paint loop.
const inks = [
  ["#050e32", "#254bf9", "#48efff", "#9d75ff"],
  ["#200b21", "#da3b4e", "#ffe4a0", "#ff8e27"],
  ["#15102e", "#763dfe", "#f79afa", "#95bcff"],
  ["#041d24", "#00776e", "#66ffd4", "#25b9fe"],
  ["#11172d", "#224c9a", "#f3f5ff", "#6db1ff"],
  ["#221332", "#b23079", "#ffafba", "#9158ff"],
];

function paint(node: HTMLCanvasElement, id: number, topic: string, large: boolean) {
  const ctx = node.getContext("2d");
  if (!ctx) return;
  const seed = Math.abs(id);
  const family = /space|energy/i.test(topic) ? 1 : /artificial|machine learning/i.test(topic) ? 0
    : /chip|semiconductor|hardware/i.test(topic) ? 3 : /program|software/i.test(topic) ? 2 : seed % inks.length;
  const [ink, base, bright, edge] = inks[family];
  const w = 1200, h = 680;
  const density = large ? 1.4 : node.clientWidth < 150 ? .22 : .64;
  node.width = w * density;
  node.height = h * density;
  ctx.scale(density, density);
  const tau = 2 * Math.PI;
  let state = seed + 13;
  function random() {
    state = Math.imul(1664525, state) + 1013904223 >>> 0;
    return state / 4294967296;
  }
  ctx.fillStyle = ink;
  ctx.fillRect(0, 0, w, h);
  function light(x: number, y: number, radius: number, color: string) {
    const glow = ctx!.createRadialGradient(x, y, 0, x, y, radius);
    glow.addColorStop(0, color);
    glow.addColorStop(1, color.slice(0, 7) + "00");
    ctx!.fillStyle = glow;
    ctx!.fillRect(0, 0, w, h);
  }
  light(800, 220, 660, base + "bc");
  light(200, 520, 530, edge + "5c");
  ctx.globalCompositeOperation = "lighter";
  const variation = (seed % 11) / 11;
  const rings = family === 1 || family === 5;
  const mesh = family === 3 || family === 4;
  const n = large ? 158 : 62;
  const steps = large ? 220 : 85;
  const gradient = ctx.createLinearGradient(0, 100, w, 320);
  [base, edge, bright, base, bright, edge].forEach((color, i) => gradient.addColorStop(i / 5, color));
  ctx.strokeStyle = gradient;
  ctx.lineWidth = large ? 1.18 : 2.4;
  // Vary the projection and curvature, keeping the brightest detail above the title.
  for (let j = 0; j < n; j++) {
    const t = j / (n - 1);
    ctx.globalAlpha = (.13 + .36 * Math.pow(Math.cos(t * 9), 4)) * (large ? 1 : 1.25);
    ctx.beginPath();
    for (let k = 0; k <= steps; k++) {
      const u = k / steps;
      let x = u * w, y: number;
      if (rings) {
        const a = u * tau;
        const r = 164 + t * 238 + 38 * Math.sin(3 * a + t * 4 + variation * 5);
        x = 756 + r * Math.cos(a) * 1.36 - 150 * Math.sin(a);
        y = 304 + r * Math.sin(a) * .79 - 120 * Math.cos(a) + 65 * Math.cos(5 * t);
      } else if (mesh) {
        y = 164 + t * 430 - 208 * Math.exp(-Math.pow((u - .61 - .2 * t) * 6, 2))
          + 68 * Math.sin(13 * u + 2.5 * t + variation * 4) + 33 * Math.cos(8 * t + 3 * u);
      } else {
        const a = 6.8 * u + variation * 1.7;
        y = 365 - u * 147 + 118 * Math.sin(a + 3.3 * t)
          + 78 * Math.sin(a * 1.66 - t * 2.8) + 100 * Math.cos(t * 3.6 + a * .67);
      }
      ctx.lineTo(x, y);
      if (random() < (mesh ? .20 : .027)) {
        ctx.fillStyle = random() < .6 ? bright : "#f1f8ff";
        const dot = random() * (large ? 2.7 : 6);
        ctx.fillRect(x, y, dot, dot);
      }
    }
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
  light(915, 100, 300, edge + "49");
  light(580, 280, 280, bright + "31");
  ctx.fillStyle = "#ffffff";
  for (let i = 0; i < (large ? 2000 : 210); i++) {
    const r = random() ** 5 * 2.5 + .35;
    ctx.globalAlpha = random() * .6;
    ctx.fillRect(random() * w, random() * h, r, r);
  }
}

export default function StoryArt({ article, large }: { article: Article; large: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const { id, category } = article;
  useEffect(() => {
    const el = canvas.current;
    if (!el) return;
    if (large || !("IntersectionObserver" in window)) {
      paint(el, id, category ?? "", large);
      return;
    }
    const observer = new IntersectionObserver(entries => {
      if (!entries[0]?.isIntersecting) return;
      paint(el, id, category ?? "", false);
      observer.disconnect();
    }, { rootMargin: "200px" });
    observer.observe(el);
    return () => observer.disconnect();
  }, [id, category, large]);
  return <canvas className="story-print" ref={canvas} aria-hidden="true" />;
}
