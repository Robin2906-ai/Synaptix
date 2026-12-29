import { useSyncExternalStore } from "react";

/** How large a story's text is. Kept on this device, never sent anywhere. */
export type TextSize = "small" | "normal" | "large";
const STORAGE_KEY = "synaptix-text-size";
const listeners = new Set<() => void>();
let current: TextSize | null = null;

export function normalizeSize(value: unknown): TextSize {
  return value === "small" || value === "large" ? value : "normal";
}

export function sizeSnapshot(): TextSize {
  if (current === null) {
    try { current = normalizeSize(window.localStorage.getItem(STORAGE_KEY)); }
    catch { current = "normal"; }
  }
  return current;
}

export function setTextSize(size: TextSize) {
  current = normalizeSize(size);
  try { window.localStorage.setItem(STORAGE_KEY, current); } catch { /* this visit only */ }
  listeners.forEach(notify => notify());
}

export function subscribeSize(notify: () => void) {
  const onStorage = (event: StorageEvent) => {
    if (event.key !== STORAGE_KEY && event.key !== null) return;
    current = normalizeSize(event.key === null ? null : event.newValue);
    notify();
  };
  listeners.add(notify);
  window.addEventListener("storage", onStorage);
  return () => { listeners.delete(notify); window.removeEventListener("storage", onStorage); };
}

export function useTextSize() {
  return useSyncExternalStore(subscribeSize, sizeSnapshot, () => "normal" as const);
}
