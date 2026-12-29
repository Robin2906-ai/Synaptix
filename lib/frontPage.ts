import type { Article } from "./api";

const LEAD_STORIES = 6;
/** A story loses one point of importance (of ten) for every this many hours behind the newest. */
const HOURS_PER_POINT = 12;
const PER_TOPIC = 2;

/** A briefing written from a headline alone is a weaker opening than one written from the story. */
const HEADLINE_ONLY_PENALTY = 0.5;

type Story = Pick<Article, "analysis_basis" | "id" | "importance" | "published_at" | "category" | "image_url">;
const time = (story: Story) => Date.parse(story.published_at ?? "") || 0;

/**
 * The stories that open the front page: important and recent first, with no
 * topic taking more than two places while others are available. Ages are
 * measured from the newest story, so the choice never changes just by waiting.
 */
export function leadStories<T extends Story>(articles: T[]): T[] {
  const newest = Math.max(0, ...articles.map(time));
  const score = (story: T) => story.importance - (newest - time(story)) / 3_600_000 / HOURS_PER_POINT
    - (story.analysis_basis === "title" ? HEADLINE_ONLY_PENALTY : 0);
  const ranked = [...articles].sort((a, b) => score(b) - score(a) || time(b) - time(a) || a.id - b.id);

  const topics = new Map<string, number>();
  const chosen: T[] = [], passed: T[] = [];
  for (const story of ranked) {
    const topic = story.category ?? "";
    const used = topics.get(topic) ?? 0;
    if (chosen.length < LEAD_STORIES && used < PER_TOPIC) {
      chosen.push(story);
      topics.set(topic, used + 1);
    } else passed.push(story);
  }
  chosen.push(...passed.slice(0, LEAD_STORIES - chosen.length));

  // Open with at least one publisher photograph when a strong story has one.
  if (chosen.length === LEAD_STORIES && !chosen.some(story => story.image_url)) {
    const photographed = ranked.slice(0, 15).find(story => story.image_url);
    if (photographed) chosen[LEAD_STORIES - 1] = photographed;
  }
  return chosen;
}
