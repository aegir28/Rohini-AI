"use client";

import { useSyncExternalStore } from "react";

/**
 * What the person should be told about the connection. "waking" is the free backend starting up after being idle;
 * "offline" is the phone having no network. Set by the HTTP client while it waits and retries, never by screens.
 */
export type Connection = "ok" | "waking" | "offline";

let state: Connection = "ok";
const listeners = new Set<() => void>();

export function setConnection(next: Connection) {
  if (next === state) return;
  state = next;
  listeners.forEach((l) => l());
}

export function getConnection(): Connection {
  return state;
}

export function useConnection(): Connection {
  return useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    () => state,
    () => "ok" as Connection,
  );
}
