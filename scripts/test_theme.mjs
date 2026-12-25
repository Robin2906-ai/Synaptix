import { stripTypeScriptTypes } from "node:module";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import vm from "node:vm";

const code = stripTypeScriptTypes(readFileSync(new URL("../lib/theme.ts", import.meta.url), "utf8"), { mode: "transform" });
const theme = await import("data:text/javascript;base64," + Buffer.from(code).toString("base64"));
const { normalizeTheme, resolveTheme, THEME_BOOTSTRAP, setThemePreference, themeSnapshot, subscribeTheme } = theme;
assert.equal(normalizeTheme("invalid"), "system");
assert.equal(resolveTheme("light", true), "light");
assert.equal(resolveTheme("dark", false), "dark");
assert.equal(resolveTheme("system", true), "dark");

const root = {dataset:{}};
const media = new EventTarget();
media.matches = true;
const prefs = new Map([["synaptix-theme","light"],["synaptix-bookmarks","malformed"]]);
const storage = {
  getItem: key => prefs.get(key) ?? null,
  setItem: (key,value) => prefs.set(key,value),
};
const windowMock = new EventTarget();
windowMock.matchMedia = () => media;
windowMock.localStorage = storage;
globalThis.document = {documentElement:root};
globalThis.window = windowMock;

// A corrupted bookmark cannot interfere with first-paint theme restoration.
vm.runInNewContext(THEME_BOOTSTRAP,{document,localStorage:storage,matchMedia:()=>media});
assert.deepEqual(root.dataset,{themePreference:"light", theme:"light"});
assert.equal(themeSnapshot(),"light:light");
let notifications = 0;
const unsubscribe = subscribeTheme(()=>notifications++);
setThemePreference("system");
assert.equal(themeSnapshot(),"system:dark");
assert.equal(root.dataset.theme,"dark");
media.matches = false;
media.dispatchEvent(new Event("change"));
assert.equal(root.dataset.theme,"light");
setThemePreference("dark");
media.dispatchEvent(new Event("change"));
assert.equal(root.dataset.theme,"dark");
const crossTab = Object.assign(new Event("storage"),{key:"synaptix-theme",newValue:"light"});
windowMock.dispatchEvent(crossTab);
assert.equal(themeSnapshot(),"light:light");
assert.ok(notifications >= 4);
unsubscribe();
const before = notifications;
windowMock.dispatchEvent(crossTab);
assert.equal(notifications,before);

// Storage denied: both initial theme and in-session control still work.
const blocked = {getItem(){throw Error("blocked");},setItem(){throw Error("blocked");}};
windowMock.localStorage = blocked;
media.matches = true;
vm.runInNewContext(THEME_BOOTSTRAP,{document,localStorage:blocked,matchMedia:()=>media});
assert.equal(root.dataset.theme,"dark");
assert.equal(root.dataset.themePreference,"system");
setThemePreference("light");
assert.equal(root.dataset.theme,"light");
assert.equal(root.dataset.themePreference,"light");
console.log("Theme preference, first-paint bootstrap, OS updates, cross-tab events and storage-denial tests passed.");
