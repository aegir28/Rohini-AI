/**
 * "Tell me when a summary is ready". Kept in its own key (the text-size preference rewrites its whole object).
 * This stores the person's choice on this device only. Nothing is sent yet: the phone app has no push service and the
 * server has no notification sender, so the Settings row says so. Read this when that work lands.
 */
export const NOTIFY_KEY = "rohini.notify-ready.v1";

export function readNotify(): boolean {
  try {
    return window.localStorage.getItem(NOTIFY_KEY) !== "off"; // on unless the person turned it off
  } catch {
    return true;
  }
}

export function saveNotify(on: boolean) {
  try {
    window.localStorage.setItem(NOTIFY_KEY, on ? "on" : "off");
  } catch {
    /* a preference only: it lasts for this page */
  }
}
