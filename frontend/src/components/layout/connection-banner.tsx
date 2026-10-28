"use client";

import { useEffect } from "react";
import { LoaderCircle, WifiOff } from "lucide-react";
import { setConnection, useConnection } from "@/lib/connectivity";

/** A calm line at the top while the backend wakes up or the phone has no network. Never a code, never an error. */
export function ConnectionBanner() {
  const state = useConnection();
  useEffect(() => {
    const off = () => setConnection("offline");
    const on = () => setConnection("ok");
    if (navigator.onLine === false) off();
    window.addEventListener("offline", off);
    window.addEventListener("online", on);
    return () => {
      window.removeEventListener("offline", off);
      window.removeEventListener("online", on);
    };
  }, []);
  if (state === "ok") return null;
  return (
    <p role="status" aria-live="polite" className="flex items-center gap-2 bg-secondary px-4 py-2 text-sm text-foreground">
      {state === "waking" ? (
        <>
          <LoaderCircle aria-hidden className="size-4 shrink-0 animate-spin motion-reduce:animate-none" />
          Starting up, please wait. This can take a minute.
        </>
      ) : (
        <>
          <WifiOff aria-hidden className="size-4 shrink-0" />
          You are offline. We will reconnect when your phone does. What you typed is kept.
        </>
      )}
    </p>
  );
}
