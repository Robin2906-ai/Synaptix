type Handler = (event: PopStateEvent) => void;

let current: Handler | null = null;

// Browsers call popstate listeners in the order they were added. This one is
// added while the scripts load, before the Next.js router adds its own, so the
// page on screen can answer Back and Forward first and stop the event there.
if (typeof window !== "undefined") window.addEventListener("popstate", event => current?.(event));

/** Answer Back and Forward until the returned function is called. */
export function onBackForward(handler: Handler): () => void {
  current = handler;
  return () => { if (current === handler) current = null; };
}
