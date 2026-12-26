"use client";

import { useEffect, useRef, useState } from "react";
import { VelocitySlider } from "./MotionControls";

/** Device-native read-aloud, never sends article text to a speech API. */
export default function ReadAloud({ text, digest = false, onStart }: {
  text: string; digest?: boolean; onStart?: () => void;
}) {
  const speech = useRef<SpeechSynthesisUtterance | null>(null);
  const running = useRef(false);
  const [active, setActive] = useState(false);
  const [note, setNote] = useState("");
  const [rate, setRate] = useState(1);
  const rateRef = useRef(1);

  useEffect(() => () => {
    running.current = false;
    if (speech.current) {
      speech.current.onend = null;
      speech.current.onerror = null;
      window.speechSynthesis?.cancel();
      speech.current = null;
    }
  }, []);

  function stop() {
    running.current = false;
    if (speech.current) {
      speech.current.onend = null;
      speech.current.onerror = null;
      window.speechSynthesis.cancel();
      speech.current = null;
    }
    setActive(false);
  }

  function toggle() {
    if (active) {
      stop();
      return;
    }
    if (!("speechSynthesis" in window) || !("SpeechSynthesisUtterance" in window)) {
      setNote("Read-aloud is unavailable in this browser.");
      return;
    }
    // Only device-local voices; do not fall back to a remote voice.
    const voices = window.speechSynthesis.getVoices().filter((v) => v.localService);
    const voice = voices.find((v) => v.lang.toLowerCase().startsWith("en"));
    if (!voice) {
      setNote("No local English voice available. Enable one in your device settings and retry.");
      return;
    }
    const parts = text.match(/.{1,220}(?:\s|$)|\S{1,220}/g) ?? [text];
    let index = 0;
    setNote("");
    setActive(true);
    running.current = true;

    function next() {
      if (!running.current || !voice) return;
      if (index >= parts.length) {
        running.current = false;
        speech.current = null;
        setActive(false);
        return;
      }
      const utterance = new SpeechSynthesisUtterance(parts[index++].trim());
      speech.current = utterance;
      utterance.voice = voice;
      utterance.lang = voice.lang;
      utterance.rate = rateRef.current;
      utterance.onend = next;
      utterance.onerror = () => {
        if (!running.current) return;
        running.current = false;
        speech.current = null;
        setActive(false);
        setNote("Playback stopped. Please retry.");
      };
      window.speechSynthesis.speak(utterance);
    }

    onStart?.();
    next();
  }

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
        <VelocitySlider value={rate} onChange={next => { rateRef.current = next; setRate(next); }} />
        {active && <small>Speed applies from the next phrase.</small>}
      </details>
      {note && <small role="status">{note}</small>}
    </div>
  );
}
