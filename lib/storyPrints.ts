import type { Article } from "./api";

type Story = Pick<Article, "id" | "title" | "category">;

/** Illustrations that suit a story, best first. They are decoration, never source photographs. */
export function suitablePrints({ title, category }: Story): number[] {
  const section = category ?? "";
  if (/space|astro/i.test(section)) return /solar|sun|storm/i.test(title) ? [1, 9] : [9, 1];
  if (/robot|automat/i.test(section)) return [5, 0];
  if (/energy|climate/i.test(section)) return [6, 1];
  if (/consumer|mobile/i.test(section)) return [8, 10];
  if (/security|privacy/i.test(section)) return [4, 3, 10];
  if (/chip|hardware|semiconductor/i.test(section)) return [2, 3, 6];
  if (/open source|network|internet|cloud/i.test(section)) return [7, 3];
  if (/bio|health|medic/i.test(section)) return [10, 7];
  if (/aviation|transport/i.test(section)) return [7, 9];
  if (/program|develop|software/i.test(section)) return /editor|terminal|test/i.test(title) ? [3, 11] : [11, 3];
  if (/artificial|machine learning|\bai\b/i.test(section))
    return /gpu|processor|chip/i.test(title) ? [2, 0, 10] : /vision|eye|image|chat/i.test(title) ? [10, 0, 11] : [0, 10, 11, 5];
  return [7, 11];
}

/**
 * Choose an illustration for each story in page order, so that nearby stories
 * look different. When every suitable one was just used, take the least recent.
 */
export function assignPrints(stories: Story[]): Map<number, number> {
  const lastUsed = new Map<number, number>();
  const prints = new Map<number, number>();
  stories.forEach((story, position) => {
    if (prints.has(story.id)) return;
    const age = (print: number) => position - (lastUsed.get(print) ?? -Infinity);
    const options = suitablePrints(story);
    const print = options.find(option => age(option) > 3)
      ?? options.reduce((best, option) => age(option) > age(best) ? option : best);
    lastUsed.set(print, position);
    prints.set(story.id, print);
  });
  return prints;
}
