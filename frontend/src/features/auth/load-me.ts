import { ApiError } from "@/lib/api/http/client";
import { fetchMe, type Me } from "@/lib/api/http/me";
import type { HttpClient } from "@/lib/api/http/client";

export const ME_ATTEMPT_MS = 15_000;
export const ME_TOTAL_MS = 90_000;
export const STARTING_MESSAGE = "Starting Agent Jenny… this can take up to a minute the first time.";

/** The backend answered "not signed in" (or refused): no point waiting. Anything else (asleep, slow, 5xx) is retried. */
export function isDefinite(error: unknown): boolean {
  return error instanceof ApiError && error.status >= 400 && error.status < 500 && error.status !== 408 && error.status !== 429;
}

let inFlight: Promise<Me> | null = null;

/**
 * GET /me with one request at a time (callers share the same promise), a 15 s limit per attempt and calm retries for up
 * to about 90 s while the sleeping backend wakes. `onWaiting` is called once the first attempt has failed.
 */
export function loadMe(
  client: HttpClient,
  onWaiting?: () => void,
  opts: { attemptMs?: number; totalMs?: number; pauseMs?: (attempt: number) => number } = {},
): Promise<Me> {
  if (inFlight) return inFlight;
  const { attemptMs = ME_ATTEMPT_MS, totalMs = ME_TOTAL_MS, pauseMs = (n) => Math.min(1000 * 2 ** n, 8000) } = opts;
  const started = Date.now();
  inFlight = (async () => {
    for (let attempt = 0; ; attempt++) {
      try {
        return await fetchMe(client, attemptMs);
      } catch (error) {
        if (isDefinite(error) || Date.now() - started + pauseMs(attempt) >= totalMs) throw error;
        onWaiting?.();
        await new Promise((r) => setTimeout(r, pauseMs(attempt)));
      }
    }
  })().finally(() => {
    inFlight = null;
  });
  return inFlight;
}
