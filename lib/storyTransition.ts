import { flushSync } from "react-dom";

const NAME = "story-picture";

/** The picture of this story that the reader can see the most of. */
function visiblePicture(id: number): HTMLElement | null {
  let best: HTMLElement | null = null, most = 0;
  for (const element of document.querySelectorAll<HTMLElement>(`[data-story-art="${id}"]`)) {
    const box = element.getBoundingClientRect();
    const area = Math.max(0, Math.min(box.right, innerWidth) - Math.max(box.left, 0))
      * Math.max(0, Math.min(box.bottom, innerHeight) - Math.max(box.top, 0));
    if (area > most) { best = element; most = area; }
  }
  return best;
}

/** Let the story's picture grow into its page. Without support, or when motion is off, just open it. */
export function openWithPicture(id: number, animate: boolean, update: () => void) {
  const picture = animate && "startViewTransition" in document && document.visibilityState === "visible"
    && !window.matchMedia("(prefers-reduced-motion: reduce)").matches ? visiblePicture(id) : null;
  if (!picture) { update(); return; }
  picture.style.viewTransitionName = NAME;
  const transition = document.startViewTransition(() => {
    picture.style.viewTransitionName = "";
    flushSync(update);
  });
  // A skipped animation still opens the story, so it is not a failure.
  transition.ready.catch(() => undefined);
}
