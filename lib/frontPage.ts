import type { Article } from "./api";

const LEAD_STORIES = 6;
/** A story loses one point of importance (of ten) for every this many hours behind the newest. */
const HOURS_PER_POINT = 12;
const PER_TOPIC = 2;
/** Variety is not worth opening with old news: stories further behind the newest wait their turn. */
const VARIETY_DAYS = 7;

/** A briefing written from a headline alone is a weaker opening than one written from the story. */
const HEADLINE_ONLY_PENALTY = 0.5;

type Story = Pick<Article, "analysis_basis" | "id" | "importance" | "published_at" | "category" | "image_url"> & { source?: string };
const time = (story: Story) => Date.parse(story.published_at ?? "") || 0;

/**
 * The stories that open the front page: important and recent first, with no
 * topic taking more than two places, and no publisher more than one, while
 * others are available. Ages are
 * measured from the newest story, so the choice never changes just by waiting.
 */
export function leadStories<T extends Story>(articles: T[]): T[] {
  const newest = Math.max(0, ...articles.map(time));
  const score = (story: T) => story.importance - (newest - time(story)) / 3_600_000 / HOURS_PER_POINT
    - (story.analysis_basis === "title" ? HEADLINE_ONLY_PENALTY : 0);
  const ranked = [...articles].sort((a, b) => score(b) - score(a) || time(b) - time(a) || a.id - b.id);

  const topics = new Map<string, number>();
  const publishers = new Set<string>();
  const chosen: T[] = [];
  const pick = (allowed: (story: T) => boolean) => {
    for (const story of ranked) {
      if (chosen.length === LEAD_STORIES) return;
      if (chosen.includes(story) || !allowed(story)) continue;
      chosen.push(story);
      topics.set(story.category ?? "", (topics.get(story.category ?? "") ?? 0) + 1);
      if (story.source) publishers.add(story.source);
    }
  };
  const newTopic = (story: T) => (topics.get(story.category ?? "") ?? 0) < PER_TOPIC
    && newest - time(story) < VARIETY_DAYS * 86_400_000;
  pick(story => newTopic(story) && !publishers.has(story.source ?? ""));
  pick(newTopic);
  pick(() => true);

  // Open with at least one publisher photograph when a strong story has one.
  if (chosen.length === LEAD_STORIES && !chosen.some(story => story.image_url)) {
    const photographed = ranked.slice(0, 15).find(story => story.image_url);
    if (photographed) chosen[LEAD_STORIES - 1] = photographed;
  }
  return chosen;
}

/** How many different publishers to show before one may appear again. */
const APART = 3;
/** How far down the list to look for another publisher, so the order stays close to newest first. */
const LOOK_AHEAD = 30;

/** The same stories in nearly the same order, with one publisher's stories spread out. */
export function mixPublishers<T extends { source: string }>(stories: T[]): T[] {
  const waiting = [...stories], mixed: T[] = [];
  while (waiting.length) {
    let next = 0;
    for (let apart = APART; apart > 0; apart--) {
      const recent = mixed.slice(-apart).map(story => story.source);
      const other = waiting.slice(0, LOOK_AHEAD).findIndex(story => !recent.includes(story.source));
      if (other >= 0) { next = other; break; }
    }
    mixed.push(...waiting.splice(next, 1));
  }
  return mixed;
}

export interface Stand<T> { publisher: string; headlines: T[] }

/** Headlines grouped by publisher, the most recently updated publisher first. */
export function newsstand<T extends { source: string; published_at: string | null }>(headlines: T[]): Stand<T>[] {
  const when = (item: T) => Date.parse(item.published_at ?? "") || 0;
  const stands = new Map<string, T[]>();
  for (const item of [...headlines].sort((a, b) => when(b) - when(a)))
    stands.set(item.source, [...(stands.get(item.source) ?? []), item]);
  return [...stands].map(([publisher, items]) => ({ publisher, headlines: items }));
}
