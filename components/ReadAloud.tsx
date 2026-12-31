"use client";

import { useEffect, useRef, useState } from "react";
import { naturalVoice, playNatural, speechParts, type Playback } from "../lib/narrator";
import { VelocitySlider } from "./MotionControls";

type Caption = { text: string; start: number; end: number };

export function localVoices() {
  const preferred = navigator.language.toLowerCase();
  const score = (v: SpeechSynthesisVoice) =>
    (/premium|natural|enhanced|neural/i.test(v.name) ? 4 : 0) +
    (v.lang.toLowerCase() === preferred ? 2 : 0) + Number(v.default);
  return window.speechSynthesis?.getVoices()
    .filter(v => v.localService && /^en(?:-|_|$)/i.test(v.lang))
    .sort((a,b) => score(b) - score(a)) ?? [];
}

function phrases(text: string) {
  // Keep natural pauses; split exceptionally long sentences at word boundaries.
  return text.replace(/([.!?])\.+(?=\s|$)/g, "$1").split(/\n+|(?<=[.!?])\s+/)
    .flatMap(sentence => sentence.match(/.{1,210}(?:\s|$)|\S{1,210}/g) ?? [])
    .map(part => part.trim()).filter(Boolean);
}

export default function ReadAloud({ text, digest = false, onPlayback }: {
  text: string; digest?: boolean; onPlayback?: (active: boolean) => void;
}) {
  const speech = useRef<SpeechSynthesisUtterance | null>(null);
  const narration = useRef<Playback | null>(null);
  const [natural, setNatural] = useState(false);
  const [active, setActive] = useState(false);
  const [note, setNote] = useState("");
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [choice, setChoice] = useState("");
  const [caption, setCaption] = useState<Caption | null>(null);
  const [rate, setRate] = useState(1);
  const rateRef = useRef(1);
  const captionBox = useRef<HTMLDivElement>(null);

  // Follow long phrases inside the caption panel without moving the article.
  useEffect(() => {
    const box = captionBox.current;
    const mark = box?.querySelector("mark");
    if (!box || !mark || !caption) return;
    if (!caption.start) {
      box.scrollTop = 0;
      return;
    }
    if (box.scrollHeight <= box.clientHeight) return;
    const bounds = box.getBoundingClientRect();
    const word = mark.getBoundingClientRect();
    if (word.top < bounds.top || word.bottom > bounds.bottom)
      box.scrollTop += word.top - bounds.top - box.clientHeight / 3;
  }, [caption]);

  useEffect(() => {
    const synth = window.speechSynthesis;
    const update = () => setVoices(localVoices());
    const timer = window.setTimeout(update, 0);
    synth?.addEventListener("voiceschanged", update);
    let mounted = true;
    void naturalVoice().then(found => { if (mounted) setNatural(found); });
    return () => {
      mounted = false;
      clearTimeout(timer);
      narration.current?.stop();
      synth?.removeEventListener("voiceschanged", update);
      if (speech.current) {
        speech.current = null;
        synth?.cancel();
      }
    };
  }, []);

  function finish() {
    speech.current = null;
    narration.current?.stop();
    narration.current = null;
    setActive(false);
    setCaption(null);
    onPlayback?.(false);
  }

  function toggle() {
    const synth = window.speechSynthesis;
    if (active) {
      finish();
      synth?.cancel();
      return;
    }
    if (natural && !choice) {
      const parts = speechParts(text);
      setNote("");
      setActive(true);
      onPlayback?.(true);
      narration.current = playNatural(parts, {
        rate: () => rateRef.current,
        onWord: (part, start, end) => setCaption(old =>
          old?.text === part.text && old.start === start ? old : { text: part.text, start, end }),
        onEnd: finish,
        onFail: index => {
          narration.current = null;
          setNatural(false);
          readWithDevice(parts.slice(index).map(part => part.text).join("\n"));
        },
      });
      return;
    }
    readWithDevice(text);
  }

  /** The device's own voice: chosen by the reader, or when the natural one is not there. */
  function readWithDevice(words: string) {
    const synth = window.speechSynthesis;
    const stopped = (reason: string) => { finish(); setNote(reason); };
    if (!synth || !window.SpeechSynthesisUtterance) {
      stopped("Read-aloud is unavailable in this browser.");
      return;
    }
    const available = localVoices();
    const voice = available.find(v => v.voiceURI === choice) ?? available[0];
    if (!voice) {
      stopped("Enable a local English voice in your device settings and retry.");
      return;
    }
    const parts = phrases(words);
    let index = 0;
    setNote("");
    setActive(true);
    onPlayback?.(true);

    function next() {
      if (index >= parts.length) return finish();
      const phrase = parts[index++];
      const utterance = new SpeechSynthesisUtterance(phrase);
      speech.current = utterance;
      utterance.voice = voice;
      utterance.lang = voice.lang;
      utterance.rate = rateRef.current;
      // Devices without word events still highlight the current phrase.
      setCaption({text:phrase, start:0, end:phrase.length});
      utterance.onboundary = event => {
        if (speech.current !== utterance || event.name === "sentence") return;
        const offset = event.charIndex;
        if (!Number.isInteger(offset) || offset < 0 || offset >= phrase.length) return;
        // Some local engines report the preceding space or omit the word length.
        const word = /\S+/.exec(phrase.slice(offset));
        if (!word) return;
        const start = offset + word.index;
        const length = event.charLength;
        const end = !word.index && Number.isInteger(length) && length > 0 && start + length <= phrase.length
          ? start + length : start + word[0].length;
        setCaption({text:phrase, start, end});
      };
      utterance.onend = () => { if (speech.current === utterance) next(); };
      const failed = () => {
        if (speech.current !== utterance) return;
        finish();
        setNote("Playback stopped. Please retry.");
      };
      utterance.onerror = failed;
      try { synth.speak(utterance); } catch { failed(); }
    }

    next();
  }

  const captions = caption && <div ref={captionBox} className="spoken-caption" aria-label="Now reading" aria-live="off">
    {caption.text.slice(0, caption.start)}<mark>{caption.text.slice(caption.start, caption.end)}</mark>{caption.text.slice(caption.end)}
  </div>;
  if (digest) return (
    <div className="digest-audio">
      <button type="button" onClick={toggle} disabled={!text.trim()} aria-pressed={active}
        aria-label={active ? "Stop top stories audio" : "Listen to top stories"}>
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          {active ? <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor"/> :
            <path d="M3 16v-4a9 9 0 0 1 18 0v4M3 15a2 2 0 0 1 2-2h2v8H5a2 2 0 0 1-2-2Zm18 0a2 2 0 0 0-2-2h-2v8h2a2 2 0 0 0 2-2Z"/>}
        </svg>
        {active ? "Stop" : "Listen all"}
      </button>
      {captions}
      {note && <small role="status">{note}</small>}
    </div>
  );

  return (
    <div className="read-aloud">
      <button type="button" className="secondary-button" onClick={toggle} disabled={!text.trim()}>
        {active ? "■ Stop listening" : "▷ Listen to briefing"}
      </button>
      <details className="reading-speed">
        <summary>Speed {Number(rate.toFixed(2))}×</summary>
        {voices.length > 0 && <select aria-label="Local English voice" value={choice}
          disabled={active} onChange={event => setChoice(event.target.value)}>
          <option value="">Automatic · {natural ? "Natural voice" : voices[0].name}</option>
          {voices.map((voice, i) => <option key={i} value={voice.voiceURI}>{voice.name} ({voice.lang})</option>)}
        </select>}
        <VelocitySlider value={rate} onChange={next => { rateRef.current = next; setRate(next); }} />
        {active && !(natural && !choice) && <small>Speed applies from the next phrase.</small>}
      </details>
      {captions}
      {note && <small role="status">{note}</small>}
    </div>
  );
}
