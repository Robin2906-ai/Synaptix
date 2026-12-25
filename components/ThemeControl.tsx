"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { setThemePreference, subscribeTheme, themeSnapshot, serverThemeSnapshot, type ThemePreference } from "../lib/theme";

export default function ThemeControl({ animate, onAnimate }: {
  animate: boolean; onAnimate: (enabled: boolean) => void;
}) {
  const [preference, resolved] = useSyncExternalStore(subscribeTheme, themeSnapshot, serverThemeSnapshot).split(":");
  const [open, setOpen] = useState(false);
  const wrapper = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    function outside(event: PointerEvent) {
      if (event.target instanceof Node && !wrapper.current?.contains(event.target)) setOpen(false);
    }
    function key(event: KeyboardEvent) {
      if (event.key === "Escape") { setOpen(false); trigger.current?.focus(); }
    }
    window.addEventListener("pointerdown", outside);
    window.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("pointerdown", outside);
      window.removeEventListener("keydown", key);
    };
  }, [open]);

  function choose(mode: ThemePreference) { setThemePreference(mode); }

  return (
    <div className="theme-control" ref={wrapper}>
      <button ref={trigger} type="button" className="theme-button"
        aria-label={`Appearance: ${preference}`} title="Appearance" aria-expanded={open}
        aria-controls="appearance-panel" onClick={() => setOpen(v => !v)}>
        <span aria-hidden="true">{preference === "system" ? "◐" : resolved === "dark" ? "☾" : "☀"}</span>
      </button>
      {open && <div id="appearance-panel" className="origin-menu" role="group" aria-label="Appearance settings">
        <h3>Appearance</h3>
        <div className="squash-switch" data-resolved={resolved} role="group" aria-label="Choose light or dark">
          <span className="squash-thumb" aria-hidden="true"/>
          <button type="button" aria-pressed={preference === "light"} onClick={() => choose("light")}>☀ Light</button>
          <button type="button" aria-pressed={preference === "dark"} onClick={() => choose("dark")}>☾ Dark</button>
        </div>
        <button type="button" className="system-choice" aria-pressed={preference === "system"} onClick={() => choose("system")}>
          <span>Follow system</span><span aria-hidden="true">{preference === "system" ? "✓" : ""}</span>
        </button>
        <label className="wire-preference">
          <input type="checkbox" checked={animate} onChange={event => onAnimate(event.target.checked)} />
          Animate headlines
        </label>
        <small className="motion-note">Your device has reduced motion enabled.</small>
      </div>}
    </div>
  );
}
