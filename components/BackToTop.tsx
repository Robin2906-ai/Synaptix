"use client";

import { useEffect, useState } from "react";
import Ink from "./Ink";

/** Offered once a reader is well down a long page. */
export default function BackToTop() {
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const update = () => setShown(window.scrollY > window.innerHeight * 1.5);
    const initial = window.setTimeout(update, 0);
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    return () => {
      window.clearTimeout(initial);
      window.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
    };
  }, []);

  if (!shown) return null;
  return <button type="button" className="back-to-top" aria-label="Back to top" title="Back to top" onClick={() => {
    // The button disappears, so keyboard focus moves to the start of the content.
    document.getElementById("content")?.focus({ preventScroll: true });
    window.scrollTo({ top: 0, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
  }}><Ink name="up" size={20} /></button>;
}
