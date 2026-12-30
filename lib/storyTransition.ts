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

const canAnimate = () => "startViewTransition" in document && document.visibilityState === "visible"
  && !window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Let the story's picture grow into its page. Without support, or when motion is off, just open it. */
export function openWithPicture(id: number, animate: boolean, update: () => void) {
  const picture = animate && canAnimate() ? visiblePicture(id) : null;
  if (!picture) { update(); return; }
  picture.style.viewTransitionName = NAME;
  const transition = document.startViewTransition(() => {
    picture.style.viewTransitionName = "";
    flushSync(update);
  });
  // A skipped animation still opens the story, so it is not a failure.
  transition.ready.catch(() => undefined);
}

/** The way back: the story's picture returns to its place in the list, or fades with the page when it has none. */
export function closeWithPicture(id: number, animate: boolean, update: () => void) {
  if (!animate || !canAnimate()) { update(); return; }
  let picture: HTMLElement | null = null;
  const transition = document.startViewTransition(() => {
    // This also puts the reader back at the same place in the list.
    flushSync(update);
    picture = visiblePicture(id);
    if (picture) picture.style.viewTransitionName = NAME;
  });
  transition.ready.catch(() => undefined);
  void transition.finished.catch(() => undefined).then(() => { if (picture) picture.style.viewTransitionName = ""; });
}
