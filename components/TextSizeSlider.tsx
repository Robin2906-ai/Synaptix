import type { CSSProperties } from "react";
import { MAX_SIZE, MIN_SIZE, SIZE_STEP, setTextSize, useTextSize } from "../lib/textSize";

/** Drag to change how large the text of stories and answers is. */
export default function TextSizeSlider() {
  const size = useTextSize();
  const filled = (size - MIN_SIZE) / (MAX_SIZE - MIN_SIZE);
  return <label className="text-size" title="Drag to change the text size">
    <span className="text-size-small" aria-hidden="true">A</span>
    <input type="range" aria-label="Text size" aria-valuetext={`${size}%`} min={MIN_SIZE} max={MAX_SIZE} step={SIZE_STEP}
      value={size} style={{ "--filled": filled } as CSSProperties} onChange={event => setTextSize(Number(event.target.value))} />
    <span className="text-size-large" aria-hidden="true">A</span>
  </label>;
}
