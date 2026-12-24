/** Preference and actual appearance are distinct. No network or user content. */
export type ThemePreference = "system" | "light" | "dark";
export type ResolvedTheme = "light" | "dark";
const STORAGE_KEY = "synaptix-theme";
const THEME_EVENT = "synaptix:theme";
const MEDIA = "(prefers-color-scheme: dark)";

export function normalizeTheme(value: unknown): ThemePreference {
  return value === "light" || value === "dark" ? value : "system";
}

export function resolveTheme(preference: ThemePreference, systemDark: boolean): ResolvedTheme {
  return preference === "system" ? (systemDark ? "dark" : "light") : preference;
}

// Runs synchronously in the document head, before the first painted theme.
// Keep this script static: it never interpolates data from a user.
export const THEME_BOOTSTRAP = `(()=>{try{let p="system";try{const v=localStorage.getItem("synaptix-theme");if(v==="light"||v==="dark")p=v}catch{}const d=p==="system"?(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"):p;document.documentElement.dataset.themePreference=p;document.documentElement.dataset.theme=d}catch{}})()`;

function currentPreference() {
  return normalizeTheme(document.documentElement.dataset.themePreference);
}

function applyTheme(preference: ThemePreference) {
  const root = document.documentElement;
  root.dataset.themePreference = preference;
  root.dataset.theme = resolveTheme(preference, window.matchMedia(MEDIA).matches);
}

export function setThemePreference(preference: ThemePreference) {
  const value = normalizeTheme(preference);
  applyTheme(value);
  try { window.localStorage.setItem(STORAGE_KEY, value); } catch { /* session only */ }
  window.dispatchEvent(new Event(THEME_EVENT));
}

export function themeSnapshot() {
  const preference = currentPreference();
  return preference + ":" + resolveTheme(preference, window.matchMedia(MEDIA).matches);
}

export function serverThemeSnapshot() { return "system:light"; }

export function subscribeTheme(notify: () => void) {
  const media = window.matchMedia(MEDIA);
  // Recover if the initial script was unavailable. The root attribute is also
  // the fallback when the browser denies storage access.
  if (!document.documentElement.dataset.themePreference) {
    let preference = currentPreference();
    try { preference = normalizeTheme(window.localStorage.getItem(STORAGE_KEY)); } catch {}
    applyTheme(preference);
  } else {
    applyTheme(currentPreference());
  }
  const onSystem = () => { applyTheme(currentPreference()); notify(); };
  const onStorage = (event: StorageEvent) => {
    if (event.key === STORAGE_KEY || event.key === null) {
      applyTheme(normalizeTheme(event.key === null ? null : event.newValue));
      notify();
    }
  };
  if (typeof media.addEventListener === "function") media.addEventListener("change", onSystem);
  else media.addListener(onSystem);
  window.addEventListener("storage", onStorage);
  window.addEventListener(THEME_EVENT, notify);
  return () => {
    if (typeof media.removeEventListener === "function") media.removeEventListener("change", onSystem);
    else media.removeListener(onSystem);
    window.removeEventListener("storage", onStorage);
    window.removeEventListener(THEME_EVENT, notify);
  };
}
