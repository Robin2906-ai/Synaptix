"use client";

import { useEffect, useRef } from "react";

type Pattern = "circuit" | "flow" | "orbit" | "field";

function patternFor(category: string | null): Pattern {
  const name = (category ?? "").toLowerCase();
  if (/semiconductor|hardware|chip|robot|network|cyber/.test(name)) return "circuit";
  if (/space|science|quantum/.test(name)) return "orbit";
  if (/ai|artificial intelligence|machine learning|program|software/.test(name)) return "flow";
  return "field";
}

// A deterministic seed makes the editorial artwork distinctive for every
// article. It is decorative, not a chart, photograph or factual illustration.
function randomAt(seed: number, index: number) {
  const value = Math.sin(seed * 1.417 + index * 78.233) * 43758.5453;
  return value - Math.floor(value);
}

function paint(ctx: CanvasRenderingContext2D, w: number, h: number, time: number,
  seed: number, pattern: Pattern, dark: boolean) {
  const color = pattern === "circuit" ? (dark ? "#8bd5d0" : "#268b94")
    : pattern === "orbit" ? (dark ? "#b3a5ff" : "#7767bc")
    : pattern === "flow" ? (dark ? "#92bdff" : "#416dbd")
    : (dark ? "#9aaedc" : "#687fb5");
  const phase = time * .00065;
  ctx.clearRect(0, 0, w, h);
  ctx.strokeStyle = color;
  ctx.fillStyle = color;
  ctx.lineWidth = Math.max(.65, Math.min(1.35, w / 210));
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  const rnd = (index: number) => randomAt(seed, index);

  if (pattern === "circuit") {
    for (let i = 0; i < 10; i++) {
      const row = (i + .5) / 10 * h;
      const bend = w * (.12 + rnd(i + 11) * .58);
      const delta = (rnd(i + 24) - .5) * h * .55;
      const end = Math.max(h * .06, Math.min(h * .94, row + delta));
      ctx.globalAlpha = .24 + rnd(i + 31) * .4;
      ctx.beginPath(); ctx.moveTo(-2, row); ctx.lineTo(bend, row);
      ctx.lineTo(bend, end); ctx.lineTo(w + 3, end); ctx.stroke();
      const p = ((phase * (.2 + rnd(i + 51) * .24) + rnd(i + 80)) % 1) * (w + Math.abs(end - row));
      const x = p < bend ? p : p < bend + Math.abs(end - row) ? bend : p - Math.abs(end - row);
      const y = p < bend ? row : p < bend + Math.abs(end - row) ? row + Math.sign(end - row) * (p - bend) : end;
      ctx.globalAlpha = .85;
      ctx.beginPath(); ctx.arc(x, y, 1.9, 0, Math.PI * 2); ctx.fill();
    }
  } else if (pattern === "flow") {
    for (let i = 0; i < 12; i++) {
      const offset = (i / 11 - .5) * h * .8;
      const frequency = 3.4 + rnd(i + 4) * .7;
      const theta = phase * .8 + rnd(i + 19) * 1.8;
      const wave = (x: number) => h * .5 + offset + Math.sin(x * frequency + theta) * h * .18
        + Math.cos(x * 5 + theta * .7 + i * .12) * h * .08;
      ctx.globalAlpha = .19 + rnd(i + 42) * .5;
      ctx.beginPath();
      for (let j = 0; j <= 32; j++) {
        const x = j / 32;
        if (j === 0) ctx.moveTo(0, wave(0)); else ctx.lineTo(x * w, wave(x));
      }
      ctx.stroke();
      const x = (rnd(i + 90) + phase * .13) % 1;
      ctx.globalAlpha = .85; ctx.beginPath(); ctx.arc(x * w, wave(x), 1.4, 0, Math.PI * 2); ctx.fill();
    }
  } else if (pattern === "orbit") {
    for (let i = 0; i < 7; i++) {
      const x = w * (.5 + (rnd(i + 12) - .5) * .3);
      const y = h * (.48 + (rnd(i + 22) - .5) * .3);
      const rx = w * (.11 + i * .057);
      const ry = h * (.15 + i * .055);
      const rotate = (rnd(i + 51) - .5) * 2;
      ctx.globalAlpha = .28 + rnd(i + 80) * .35;
      ctx.beginPath(); ctx.ellipse(x,y,rx,ry,rotate,0,Math.PI*2); ctx.stroke();
      const a = phase * (.7 + i * .11) + rnd(i + 33) * Math.PI * 2;
      const dx = rx * Math.cos(a), dy = ry * Math.sin(a);
      ctx.globalAlpha = .9; ctx.beginPath();
      ctx.arc(x + dx * Math.cos(rotate) - dy * Math.sin(rotate), y + dx * Math.sin(rotate) + dy * Math.cos(rotate), 1.9, 0, Math.PI * 2); ctx.fill();
    }
  } else {
    const count = w > 450 ? 260 : 96;
    for (let i = 0; i < count; i++) {
      const u = rnd(i * 3);
      const v = rnd(i * 3 + 1);
      const z = rnd(i * 3 + 2);
      const x = u * w;
      const wave = Math.sin(u * 7.5 + phase + z * 2) * h * .22;
      const y = h * .5 + (v - .5) * h * .66 + wave;
      const glow = .5 + .5 * Math.sin(phase * 2 + i * .6);
      ctx.globalAlpha = .21 + .63 * z * glow;
      ctx.beginPath(); ctx.arc(x, y, .8 + z * 1.25, 0, Math.PI * 2); ctx.fill();
    }
  }
  ctx.globalAlpha = 1;
}

/** No network, stored user data, paid generation or media dependencies.
 * Only visible canvases animate at 20fps, and hidden tabs stop completely. */
export default function SignalArtwork({ seed, category, animate, hero = false }: {
  seed: number; category: string | null; animate: boolean; hero?: boolean;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const elapsed = useRef(0);

  useEffect(() => {
    const element = canvas.current;
    const ctx = element?.getContext("2d");
    if (!element || !ctx) return;
    const drawing = ctx;
    const surface = element;
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const pattern = hero ? "field" : patternFor(category);
    let timer: ReturnType<typeof setTimeout> | null = null;
    let visible = false, last = 0, w = 0, h = 0;
    let dark = false;

    function readTheme() {
      // Story artwork sits over dark photographic illustrations in both
      // themes; the home particle field still follows the actual theme.
      dark = !hero || document.documentElement.dataset.theme === "dark" ||
        (!document.documentElement.dataset.theme && window.matchMedia("(prefers-color-scheme: dark)").matches);
    }
    function draw() { if (w && h) paint(drawing, w, h, elapsed.current, seed, pattern, dark); }
    function stop() {
      if (timer !== null) clearTimeout(timer);
      timer = null; last = 0;
      surface.dataset.animating = "false";
    }
    function tick() {
      timer = null;
      if (!animate || media.matches || !visible || document.hidden) { stop(); return; }
      const now = performance.now();
      if (last) elapsed.current += Math.min(100, now - last);
      last = now;
      draw();
      surface.dataset.animating = "true";
      timer = setTimeout(tick, 50);
    }
    function reconcile() {
      if (animate && !media.matches && visible && !document.hidden) {
        if (timer === null) tick();
      } else { stop(); draw(); }
    }
    function resize() {
      const bounds = surface.getBoundingClientRect();
      w = Math.round(bounds.width); h = Math.round(bounds.height);
      if (!w || !h) return;
      const dpr = Math.min(1.5, window.devicePixelRatio || 1);
      surface.width = Math.round(w * dpr); surface.height = Math.round(h * dpr);
      drawing.setTransform(dpr, 0, 0, dpr, 0, 0);
      draw();
    }
    readTheme();
    resize();
    const observer = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; reconcile(); });
    const dimensions = new ResizeObserver(resize);
    const theme = new MutationObserver(() => { readTheme(); draw(); });
    observer.observe(surface); dimensions.observe(surface); theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    media.addEventListener("change", reconcile);
    document.addEventListener("visibilitychange", reconcile);
    return () => {
      stop(); observer.disconnect(); dimensions.disconnect(); theme.disconnect();
      media.removeEventListener("change", reconcile);
      document.removeEventListener("visibilitychange", reconcile);
    };
  }, [seed, category, animate, hero]);

  return <canvas ref={canvas} className={hero ? "hero-motion-art" : "story-motion-art"} aria-hidden="true" data-animating="false"/>;
}
