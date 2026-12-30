import { useSyncExternalStore } from "react";

/** How large a story's text is. Kept on this device, never sent anywhere. */
export type TextSize = number; // Per cent of the usual size
export const MIN_SIZE = 80, MAX_SIZE = 160, SIZE_STEP = 5;
const NORMAL = 100;
/** The three choices this replaced. */
const EARLIER: Record<string, TextSize> = { small: 85, normal: NORMAL, large: 125 };
const STORAGE_KEY = "synaptix-text-size";
const listeners = new Set<() => void>();
let current: TextSize | null = null;

export function normalizeSize(value: unknown): TextSize {
  if (typeof value === "string" && Object.hasOwn(EARLIER, value)) return EARLIER[value];
  const size = typeof value === "string" && value.trim() ? Number(value) : value;
  if (typeof size !== "number" || !Number.isFinite(size)) return NORMAL;
  return Math.min(MAX_SIZE, Math.max(MIN_SIZE, Math.round(size / SIZE_STEP) * SIZE_STEP));
}

export function sizeSnapshot(): TextSize {
  if (current === null) {
    try { current = normalizeSize(window.localStorage.getItem(STORAGE_KEY)); }
    catch { current = NORMAL; }
  }
  return current;
}

export function setTextSize(size: TextSize) {
  current = normalizeSize(size);
  try { window.localStorage.setItem(STORAGE_KEY, String(current)); } catch { /* this visit only */ }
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
  return useSyncExternalStore(subscribeSize, sizeSnapshot, () => NORMAL);
}
