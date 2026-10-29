/**
 * Which finished cases the person has already opened on this phone, so the drawer can mark a new result. A convenience
 * only: if storage is unavailable nothing is marked and nothing breaks.
 */
const KEY = "sevoai.seenCases.v1";
export const SEEN_EVENT = "rohini:seen";

export function readSeen(): Set<string> {
  try {
    const raw = JSON.parse(window.localStorage.getItem(KEY) ?? "[]");
    return new Set(Array.isArray(raw) ? raw.filter((x): x is string => typeof x === "string") : []);
  } catch {
    return new Set();
  }
}

export function markSeen(caseId: string) {
  if (!caseId) return;
  const seen = readSeen();
  if (seen.has(caseId)) return;
  seen.add(caseId);
  try {
    // Keep it small: the newest 200 are plenty.
    window.localStorage.setItem(KEY, JSON.stringify([...seen].slice(-200)));
  } catch {
    /* a convenience only */
  }
  window.dispatchEvent(new Event(SEEN_EVENT));
}
