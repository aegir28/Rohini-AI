import { API_PREFIX } from "./client";

/**
 * The free backend sleeps when idle and takes up to a minute to start. Called when the landing or login page loads, so
 * it is already awake by the time the person signs in. Fire and forget: no token, no result, never throws.
 */
export function wakeBackend(base: string | undefined = process.env.NEXT_PUBLIC_API_BASE_URL): undefined {
  if (!base || process.env.NEXT_PUBLIC_API_MODE !== "http") return;
  try {
    void fetch(`${base.replace(/\/+$/, "")}${API_PREFIX}/health`, { method: "GET", cache: "no-store", keepalive: true }).catch(() => {});
  } catch {
    /* nothing to do */
  }
  return undefined;
}
