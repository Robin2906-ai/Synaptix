import type { CSSProperties } from "react";
import { suitablePrints } from "./storyPrints";

/** Each cut-out picture sits on its own flat colour. Text on it is black or white, whichever reads best. */
export const TONES: readonly { ground: string; ink: string }[] = [
  { ground: "#0a2ae0", ink: "#fff" }, { ground: "#a81c10", ink: "#fff" }, { ground: "#6ad8c0", ink: "#111" },
  { ground: "#f8c40a", ink: "#111" }, { ground: "#f43f63", ink: "#111" }, { ground: "#6d8ad2", ink: "#111" },
  { ground: "#fbe604", ink: "#111" }, { ground: "#b080e2", ink: "#111" }, { ground: "#f95906", ink: "#111" },
  { ground: "#07304c", ink: "#fff" }, { ground: "#36c6b2", ink: "#111" }, { ground: "#f64f43", ink: "#111" },
];
/** These contain writing or a map, so they are never mirrored. */
const FIXED = new Set([3, 7]);

export const posterArt = (print: number, small = false) => `/posters/${print}${small ? "-small" : ""}.webp`;
export const canMirror = (print: number) => !FIXED.has(print);

export function toneStyle(print: number): CSSProperties {
  const { ground, ink } = TONES[print];
  return { "--tone": ground, "--tone-ink": ink } as CSSProperties;
}

/** One steady colour for a topic, whatever its stories are about. */
export function topicStyle(category: string | null | undefined): CSSProperties {
  return toneStyle(suitablePrints({ id: 0, title: "", category: category ?? null })[0]);
}

/** Long headlines are set smaller, so that every poster stays whole. */
export function headlineSize(title: string): "xl" | "l" | "m" | "s" {
  return title.length <= 38 ? "xl" : title.length <= 62 ? "l" : title.length <= 92 ? "m" : "s";
}

/** Heights between 0 and 1 along a torn paper edge. The same seed always tears the same way. */
export function tornEdge(seed: number, points = 48): number[] {
  let state = (Math.abs(Math.trunc(seed)) % 2147483646) + 1;
  const next = () => (state = (state * 16807) % 2147483647) / 2147483647;
  next();
  return Array.from({ length: points + 1 }, () => Math.round(next() * 1000) / 1000);
}

/** A clip-path with a torn top, and optionally a torn bottom. The tear is as deep as --tear in the style sheet. */
export function tornPath(seed: number, bottom = false): string {
  const at = (index: number, all: number[]) => `${(index / (all.length - 1) * 100).toFixed(2)}%`;
  const top = tornEdge(seed).map((y, i, all) => `${at(i, all)} calc(var(--tear) * ${y})`);
  const base = bottom
    ? tornEdge(seed + 91).map((y, i, all) => `${at(i, all)} calc(100% - var(--tear) * ${y})`).reverse()
    : ["100% 100%", "0% 100%"];
  return `polygon(${[...top, ...base].join(",")})`;
}
