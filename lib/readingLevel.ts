import { useSyncExternalStore } from "react";

/** How a briefing is worded. Kept on this device, never sent anywhere. */
export type ReadingLevel = "simple" | "standard";
const STORAGE_KEY = "synaptix-reading-level";
const listeners = new Set<() => void>();
let current: ReadingLevel | null = null;

export function normalizeLevel(value: unknown): ReadingLevel {
  return value === "simple" ? "simple" : "standard";
}

export function levelSnapshot(): ReadingLevel {
  if (current === null) {
    try { current = normalizeLevel(window.localStorage.getItem(STORAGE_KEY)); }
    catch { current = "standard"; }
  }
  return current;
}

export function setReadingLevel(level: ReadingLevel) {
  current = normalizeLevel(level);
  try { window.localStorage.setItem(STORAGE_KEY, current); } catch { /* this visit only */ }
  listeners.forEach(notify => notify());
}

export function subscribeLevel(notify: () => void) {
  const onStorage = (event: StorageEvent) => {
    if (event.key !== STORAGE_KEY && event.key !== null) return;
    current = normalizeLevel(event.key === null ? null : event.newValue);
    notify();
  };
  listeners.add(notify);
  window.addEventListener("storage", onStorage);
  return () => { listeners.delete(notify); window.removeEventListener("storage", onStorage); };
}

export function useReadingLevel() {
  return useSyncExternalStore(subscribeLevel, levelSnapshot, () => "standard" as const);
}
