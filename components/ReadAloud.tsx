"use client";

import { useEffect, useRef, useState } from "react";
import { VelocitySlider } from "./MotionControls";

/** Device-native read-aloud, never sends article text to a speech API. */
export default function ReadAloud({ text }: { text: string }) {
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

    next();
  }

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
