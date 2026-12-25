/** Reused original Synaptix topic artwork. It is representative, not news photography. */
function tile(category: string | null) {
  const name = (category ?? "").toLowerCase();
  if (/semiconductor|chip|processor|hardware|graphics/.test(name)) return "chip";
  if (/space|astronomy|astrophysics/.test(name)) return "space";
  if (/robot|manufactur|industrial|automotive|energy/.test(name)) return "robot";
  if (/network|cyber|security|cloud|infrastructure/.test(name)) return "network";
  if (/artificial intelligence|machine learning|\bai\b|data science/.test(name)) return "ai";
  return "desk";
}

export default function StoryBackdrop({ category }: { category: string | null }) {
  return <div className={`editorial-art editorial-art-${tile(category)}`} role="img" aria-label="AI-generated topic illustration, not a photograph of the reported event">
    <span>Topic illustration</span>
  </div>;
}
