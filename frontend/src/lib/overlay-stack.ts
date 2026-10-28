"use client";

import { useEffect, useRef } from "react";

/**
 * Open dialogs and sheets, newest last. The phone's Back button asks `window.__closeTopOverlay()` first (see MainActivity):
 * if something is open it closes that and the screen stays where it is; only when nothing is open does Back go back.
 */
const stack: Array<() => void> = [];

export function closeTopOverlay(): boolean {
  const close = stack.pop();
  if (!close) return false;
  close();
  return true;
}

if (typeof window !== "undefined") {
  (window as unknown as { __closeTopOverlay?: () => boolean }).__closeTopOverlay = closeTopOverlay;
}

/** Registers `close` while `open` is true. */
export function useOverlayBack(open: boolean | undefined, close: () => void) {
  const latest = useRef(close);
  latest.current = close;
  useEffect(() => {
    if (!open) return;
    const entry = () => latest.current();
    stack.push(entry);
    return () => {
      const at = stack.lastIndexOf(entry);
      if (at !== -1) stack.splice(at, 1);
    };
  }, [open]);
}
