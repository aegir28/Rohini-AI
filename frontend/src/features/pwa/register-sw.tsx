"use client";

import { useEffect } from "react";

/** Registers the offline shell worker (public/sw.js). Production only, so development reloads are never stale. */
export function RegisterServiceWorker() {
  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !("serviceWorker" in navigator)) return;
    navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {});
  }, []);
  return null;
}
