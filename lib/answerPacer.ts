// Render at most once per 32 ms. Catch up to large bursts without imposing
// a fixed per-letter delay on long answers or a timer on network requests.
export function answerPacer(render: (value: string) => void, signal: AbortSignal) {
  let target = "";
  let shown = 0;
  let frame: number | undefined;
  let previous = -Infinity;
  let resolve: (() => void) | undefined;
  let deadline = Infinity;
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");

  function stop() {
    if (frame !== undefined) cancelAnimationFrame(frame);
    frame = undefined;
    document.removeEventListener("visibilitychange", schedule);
    reduced.removeEventListener("change", schedule);
    signal.removeEventListener("abort", stop);
    resolve?.();
  }

  function tick(now: number) {
    frame = undefined;
    if (signal.aborted) return;
    if (now - previous >= 32 || now >= deadline) {
      previous = now;
      const left = target.length - shown;
      const frames = Math.max(1, Math.min(9, Math.floor((deadline - now) / 32)));
      shown = Math.min(target.length, shown + Math.max(2, Math.ceil(left / frames)));
      // Don't split UTF-16 surrogate pairs.
      if (/[\uD800-\uDBFF]/.test(target.charAt(shown - 1)) && shown < target.length) shown++;
      render(target.slice(0, shown));
    }
    schedule();
  }

  function schedule() {
    if (signal.aborted) return;
    if (document.hidden || reduced.matches) {
      if (frame !== undefined) cancelAnimationFrame(frame);
      frame = undefined;
      if (shown !== target.length) render(target);
      shown = target.length;
    }
    if (shown < target.length) frame ??= requestAnimationFrame(tick);
    else if (resolve) stop();
  }

  signal.addEventListener("abort", stop, {once: true});
  document.addEventListener("visibilitychange", schedule);
  reduced.addEventListener("change", schedule);
  return {
    update(text: string) {
      target = text;
      schedule();
    },
    async finish(text: string) {
      signal.throwIfAborted();
      if (!text.startsWith(target)) return; // the final response supersedes a revised draft
      target = text;
      deadline = performance.now() + 480;
      await new Promise<void>((done) => {
        resolve = done;
        schedule();
      });
      signal.throwIfAborted();
    },
    stop,
  };
}
