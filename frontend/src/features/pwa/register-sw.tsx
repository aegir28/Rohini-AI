"use client";

import { useEffect } from "react";

/** Registers the offline shell worker (public/sw.js). Website production only: the phone app already carries its own files. */
export function RegisterServiceWorker() {
  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || process.env.NEXT_PUBLIC_TARGET === "app" || !("serviceWorker" in navigator)) return;
    navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {});
  }, []);
  return null;
}
