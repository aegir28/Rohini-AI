/** Browser storage that never throws (private windows and blocked storage just behave as empty). */
function wrap(get: () => Storage | undefined) {
  return {
    get(key: string): string | null {
      try {
        return get()?.getItem(key) ?? null;
      } catch {
        return null;
      }
    },
    set(key: string, value: string): void {
      try {
        get()?.setItem(key, value);
      } catch {
        /* a preference only */
      }
    },
    remove(key: string): void {
      try {
        get()?.removeItem(key);
      } catch {
        /* nothing to remove */
      }
    },
  };
}
export const local = wrap(() => (typeof window === "undefined" ? undefined : window.localStorage));
export const session = wrap(() => (typeof window === "undefined" ? undefined : window.sessionStorage));

export const KEYS = {
  mockSession: "rohini.v2.session",
  activeProfile: "rohini.v2.active",
  chosen: "rohini.v2.chosen",
  draft: "rohini.v2.draft",
} as const;
