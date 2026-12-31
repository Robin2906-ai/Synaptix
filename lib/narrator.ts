import { API_URL } from "./api";

export type Part = { text: string; paragraph: boolean };
export type Playback = { stop: () => void };

const PART_CHARS = 280;
// Short and silent. Playing it inside the click lets the browser start the voice a moment later.
const SILENCE = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAwF0AAIC7AAACABAAZGF0YQAAAAA=";

let known: Promise<boolean> | null = null;

/** Whether this server has the natural voice. Otherwise the device's own voice reads. */
export function naturalVoice() {
  known ??= fetch(`${API_URL}/speech`, { cache: "no-store" })
    .then(async response => response.ok && (await response.json()).available === true)
    .catch(() => { known = null; return false; });
  return known;
}

/** Split long sentences at a pause, or else between words. */
function pieces(sentence: string, limit: number) {
  const found: string[] = [];
  let rest = sentence;
  while (rest.length > limit) {
    const head = rest.slice(0, limit);
    const pause = Math.max(...[", ", "; ", ": "].map(mark => head.lastIndexOf(mark) + 1));
    const cut = pause > limit / 3 ? pause : head.lastIndexOf(" ") > 0 ? head.lastIndexOf(" ") : limit;
    found.push(rest.slice(0, cut).trim());
    rest = rest.slice(cut).trim();
  }
  return rest ? [...found, rest] : found;
}

/**
 * Parts to speak. Sentences of a paragraph stay together, because the voice keeps its flow across them.
 * The first part is one sentence, so listening starts quickly.
 */
export function speechParts(text: string): Part[] {
  const parts: Part[] = [];
  for (const line of text.split(/\n+/).map(value => value.replace(/\s+/g, " ").trim()).filter(Boolean)) {
    let current = "";
    for (const sentence of line.split(/(?<=[.!?]["”’)]?)\s+(?=["“‘(]?[A-Z0-9])/).flatMap(value => pieces(value, PART_CHARS))) {
      if (current && (!parts.length || current.length + sentence.length + 1 > PART_CHARS)) {
        parts.push({ text: current, paragraph: false });
        current = sentence;
      } else current = current ? `${current} ${sentence}` : sentence;
    }
    if (current) parts.push({ text: current, paragraph: true });
  }
  return parts;
}

/** The word being spoken, estimated from the time passed. Longer words and pauses take longer to say. */
export function spokenWord(text: string, progress: number) {
  const words = [...text.matchAll(/\S+/g)].map(match => ({ start: match.index, end: match.index + match[0].length,
    weight: 2 + match[0].length + (/\d/.test(match[0]) ? match[0].length * 1.5 : 0) + (/[.!?]$/.test(match[0]) ? 5 : /[,;:]$/.test(match[0]) ? 3 : 0) }));
  let left = Math.min(1, Math.max(0, progress)) * words.reduce((sum, word) => sum + word.weight, 0);
  return words.find(word => (left -= word.weight) < 0) ?? words.at(-1) ?? { start: 0, end: 0 };
}

async function sound(part: Part, signal: AbortSignal) {
  const response = await fetch(`${API_URL}/speech`, { method: "POST", signal,
    headers: { "Content-Type": "application/json" }, body: JSON.stringify(part) });
  if (!response.ok) throw new Error("No voice");
  return URL.createObjectURL(await response.blob());
}

/** Play the parts in order, preparing the next one meanwhile. Call it directly from a click. */
export function playNatural(parts: Part[], { rate, onWord, onEnd, onFail }: {
  rate: () => number;
  onWord?: (part: Part, start: number, end: number) => void;
  onEnd: () => void;
  /** The voice stopped working. The given part has not been read yet. */
  onFail: (index: number) => void;
}): Playback {
  const audio = new Audio(SILENCE);
  const control = new AbortController();
  const urls: string[] = [];
  let frame = 0;
  const unlocked = audio.play().catch(() => {});

  function load(index: number) {
    const loading = sound(parts[index], control.signal).then(url => {
      urls.push(url);
      if (control.signal.aborted) release();
      return url;
    });
    loading.catch(() => {});
    return loading;
  }
  function release() { urls.splice(0).forEach(url => URL.revokeObjectURL(url)); }
  function stop() {
    control.abort();
    cancelAnimationFrame(frame);
    audio.pause();
    release();
  }

  async function run() {
    let index = 0;
    let ready = load(0);
    try {
      await unlocked;
      for (; index < parts.length; index++) {
        const part = parts[index];
        const url = await ready;
        if (control.signal.aborted) return;
        if (index + 1 < parts.length) ready = load(index + 1);
        audio.src = url;
        audio.playbackRate = rate();
        const ended = new Promise<void>((resolve, reject) => {
          audio.onended = () => resolve();
          audio.onerror = () => reject(new Error("Playback"));
        });
        ended.catch(() => {});
        await audio.play();
        const follow = () => {
          if (control.signal.aborted) return;
          audio.playbackRate = rate();
          // The file ends in a pause, which is not part of the words.
          const spoken = audio.duration - (part.paragraph ? 0.7 : 0.32);
          if (onWord && Number.isFinite(spoken)) {
            const word = spokenWord(part.text, audio.currentTime / Math.max(0.1, spoken));
            onWord(part, word.start, word.end);
          }
          frame = requestAnimationFrame(follow);
        };
        follow();
        await ended;
        cancelAnimationFrame(frame);
        if (control.signal.aborted) return;
        URL.revokeObjectURL(url);
      }
      stop();
      onEnd();
    } catch {
      if (control.signal.aborted) return;
      stop();
      onFail(index);
    }
  }
  if (parts.length) void run(); else onEnd();
  return { stop };
}
