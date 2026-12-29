/** What to tell a reader who reached a chat limit, given the seconds until they may retry. */
export function limitMessage(seconds: number | null): string {
  if (seconds === null) return "The assistant is busy or a question limit was reached. Please try again later.";
  if (seconds <= 10) return "The assistant is busy. Please try again in a few seconds.";
  if (seconds <= 90) return "You’re asking quickly. Please try again in about a minute.";
  if (seconds < 3600) return `Please try again in about ${Math.ceil(seconds / 60)} minutes.`;
  const hours = Math.ceil(seconds / 3600);
  return `The question limit for now has been reached. Please try again ${hours >= 20 ? "tomorrow" : `in about ${hours} ${hours === 1 ? "hour" : "hours"}`}. You can keep reading the news.`;
}
