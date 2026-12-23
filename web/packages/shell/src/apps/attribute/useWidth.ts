import { useCallback, useRef, useState } from "react";

/** A ref for an element, and its width in pixels (at least `min`), followed from whenever it appears. */
export function useWidth(min: number): [(el: Element | null) => void, number] {
  const [width, setWidth] = useState(min);
  const watch = useRef<ResizeObserver>();
  const ref = useCallback(
    (el: Element | null) => {
      watch.current?.disconnect();
      if (!el) return;
      watch.current = new ResizeObserver(([entry]) => entry && setWidth(Math.max(min, entry.contentRect.width)));
      watch.current.observe(el);
    },
    [min],
  );
  return [ref, width];
}
