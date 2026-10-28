"use client";

import { useCallback, useEffect, useRef, useState } from "react";

/**
 * A text box whose content survives the app being closed or killed by the phone, or the network going away: it is kept in
 * the app's private storage as you type and removed when the box is emptied (after sending). Storage failing never breaks
 * the box. Keys start with "sevoai." like the other settings.
 */
export function useDraft(key: string): [string, (value: string) => void] {
  const storageKey = `sevoai.draft.${key}`;
  const [value, setValue] = useState("");
  const loaded = useRef(false);

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(storageKey);
      if (saved && !loaded.current) setValue(saved);
    } catch {
      /* private mode or blocked storage: the box still works */
    }
    loaded.current = true;
  }, [storageKey]);

  const update = useCallback(
    (next: string) => {
      setValue(next);
      try {
        if (next) window.localStorage.setItem(storageKey, next);
        else window.localStorage.removeItem(storageKey);
      } catch {
        /* ignore */
      }
    },
    [storageKey],
  );
  return [value, update];
}
