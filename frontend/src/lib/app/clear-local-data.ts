import { clearCache } from "@/v2/lib/swr";

/**
 * Remove what the app keeps on this phone about a person: unsent chat drafts (health text typed into the box), the
 * last person chosen, which cases were seen, mock-mode data and the pending-consent flag. Called on sign-out and after
 * account deletion, so the next person on a shared or resold phone finds nothing.
 *
 * Kept on purpose: display settings that hold no personal data (colour theme, text size, chosen language).
 * Supabase removes its own session keys (`sb-*`) when it signs out.
 */
const OURS = ["sevoai.", "advisorai.", "rohini."];
const KEEP = ["sevoai.theme.", "advisorai.prefs.", "sevoai.reportLanguage."];

function sweep(store: Storage | undefined) {
  if (!store) return;
  try {
    const keys: string[] = [];
    for (let i = 0; i < store.length; i++) {
      const key = store.key(i);
      if (key) keys.push(key);
    }
    for (const key of keys) {
      if (OURS.some((p) => key.startsWith(p)) && !KEEP.some((p) => key.startsWith(p))) store.removeItem(key);
    }
  } catch {
    /* blocked storage: nothing was stored, nothing to clear */
  }
}

export function clearHealthDataOnDevice(): void {
  clearCache(); // the in-memory read cache (reports, report list) goes with the stored data
  if (typeof window === "undefined") return;
  sweep(window.localStorage);
  sweep(window.sessionStorage);
}
