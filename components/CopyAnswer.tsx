"use client";

import { useEffect, useState } from "react";

export default function CopyAnswer({ text }: { text: string }) {
  const [result, setResult] = useState("");
  useEffect(() => {
    if (!result) return;
    const timer = window.setTimeout(() => setResult(""), 3000);
    return () => window.clearTimeout(timer);
  }, [result]);
  async function copy() {
    try { await navigator.clipboard.writeText(text); setResult("Copied"); }
    catch { setResult("Copying is unavailable"); }
  }
  return <div className="answer-tools">
    <button type="button" onClick={() => void copy()}>Copy answer</button>
    <span role="status">{result}</span>
  </div>;
}
