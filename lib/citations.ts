const GROUP = /\[Articles?\s+\d+(?:(?:\s*,\s*(?:and\s+)?|\s*(?:and|&|;)\s*)(?:Articles?\s+)?\d+)*\]/gi;

/** Answers sometimes group sources, as in [Articles 1, 12]. Each one becomes its own [Article 1] [Article 12]. */
export function singleCitations(text: string): string {
  return text.replace(GROUP, group => group.match(/\d+/g)!.map(number => `[Article ${number}]`).join(" "));
}
