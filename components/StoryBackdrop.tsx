/** A single bundled atlas of six original representative topic illustrations.
 * It never claims to document an actual news event and makes no external request. */
function tile(category: string | null) {
  const name = (category ?? "").toLowerCase();
  if (/semiconductor|chip|processor|hardware|graphics/.test(name)) return "chip";
  if (/space|astronomy|astrophysics/.test(name)) return "space";
  if (/robot|manufactur|industrial|automotive|energy/.test(name)) return "robot";
  if (/network|cyber|security|cloud|infrastructure/.test(name)) return "network";
  if (/artificial intelligence|machine learning|\bai\b|data science/.test(name)) return "ai";
  if (/program|software|consumer|business|open source|mobile/.test(name)) return "desk";
  return "desk";
}

export default function StoryBackdrop({ category }: { category: string | null }) {
  return <>
    <div className={`story-photo story-photo-${tile(category)}`} aria-hidden="true"/>
    <span className="story-photo-credit" aria-label="AI-generated topic illustration" title="AI-generated representative topic artwork, not a photograph of the reported event">Illustration</span>
  </>;
}
