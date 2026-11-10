/**
 * "Tell me when a summary is ready", saved per signed-in account on this phone (like the theme), so a second person who
 * signs in on the same phone is never registered for notices they did not choose. The words are "on", "off", or nothing
 * yet: nothing means the person has not been asked, and they are asked once, when they start their first review.
 * Kept in its own key (the text-size preference rewrites its whole object).
 */
export type NotifyChoice = "on" | "off" | "unset";
export const NOTIFY_KEY_PREFIX = "rohini.notify-ready.v2.";
const keyOf = (user: string) => `${NOTIFY_KEY_PREFIX}${user.toLowerCase()}`;

export function readNotify(user: string | null | undefined): NotifyChoice {
  if (!user) return "unset";
  try {
    const v = window.localStorage.getItem(keyOf(user));
    return v === "on" || v === "off" ? v : "unset";
  } catch {
    return "unset";
  }
}

export function saveNotify(user: string | null | undefined, choice: "on" | "off") {
  if (!user) return;
  try {
    window.localStorage.setItem(keyOf(user), choice);
  } catch {
    /* a preference only: it lasts for this page */
  }
}
