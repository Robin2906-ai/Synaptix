import type {Article} from "./api";

export type Scene = {label: string; text: string; seconds: number};

// Extract complete sentences only. Never cut a qualification off at a word limit.
export function storyboard(article: Article): Scene[] {
  const scenes: Scene[] = [];
  const seen = new Set<string>();
  let total = 0;
  function add(label: string, value: string, budget: number) {
    const text = value.replace(/\s+/g," ").trim();
    const key = text.toLowerCase().replace(/[.!?]+$/, "");
    const seconds = Math.max(4, Math.ceil(text.split(" ").length / 2.45 + .6));
    if (!key || seen.has(key) || text.length > 200 || seconds > budget || total + seconds > 42) return false;
    seen.add(key);
    scenes.push({label, text, seconds});
    total += seconds;
    return true;
  }
  add("Headline", article.title, 10);
  const fields = [
    ["What happened", article.ai_summary],
    ["How it works", article.beginner_explanation],
    ["Why it matters", article.why_it_matters],
  ] as const;
  const segmenter = typeof Intl.Segmenter === "function" ? new Intl.Segmenter("en", {granularity:"sentence"}) : null;
  for (const [label, value] of fields) {
    if (!value?.trim()) continue;
    const clean = value.replace(/\s+/g, " ").trim();
    const sentences = segmenter ? Array.from(segmenter.segment(clean), x=>x.segment.trim()) : [clean];
    let remaining = 14;
    for (const sentence of sentences) {
      if (!add(label, sentence, remaining)) break;
      remaining -= scenes[scenes.length-1].seconds;
    }
  }
  if (!scenes.some(s => s.label !== "Headline")) return [];
  if (total >= 24) {
    for (let i = 0; total < 27; i++, total++) scenes[i % scenes.length].seconds++;
  }
  scenes.push({label:"Source", text:article.source || "Publisher unavailable", seconds:3});
  return scenes;
}

export function lengthOf(scenes: Scene[]) {
  return scenes.reduce((sum, scene) => sum + scene.seconds, 0);
}
