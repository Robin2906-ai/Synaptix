export type StoryLayout = "lead" | "side" | "brief";
export type Spread<T> = { lead?: T; sides: T[]; briefs: T[] };

const SPREAD = 7;

/** Groups of seven keep every row full. A few last stories get rows that fit their number. */
export function spreads<T>(stories: T[]): Spread<T>[] {
  const found: Spread<T>[] = [];
  for (let at = 0; at < stories.length; at += SPREAD) {
    const group = stories.slice(at, at + SPREAD);
    // One, two or four make one even row.
    if (group.length < 3 || group.length === 4) found.push({ sides: [], briefs: group });
    else found.push({ lead: group[0], sides: group.slice(1, 3), briefs: group.slice(3) });
  }
  return found;
}

/** Whole sentences for the lines under a headline, so that they are never cut off in the middle. */
export function standfirst(text: string, room = 0) {
  const sentences = text.replace(/\s+/g, " ").trim().split(/(?<=[.!?]["”’)]?) (?=["“‘(]?[A-Z0-9])/);
  let found = sentences[0];
  for (const next of sentences.slice(1)) {
    // A piece this short is an abbreviation, such as "U.S.", rather than a sentence.
    if (found.length >= 30 && found.length + next.length > room) break;
    found += " " + next;
  }
  return found;
}
