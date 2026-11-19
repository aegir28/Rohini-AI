/**
 * Addresses that leave the app. The Android app carries its own screens and there is no website, so inside it
 * `window.location.origin` is the phone's own `https://localhost`: an address nobody else can open. Anything meant
 * for another person has to be a Google Play address, or an address on a web origin the owner has really set up.
 */
export const PLAY_PACKAGE = "ai.rohini.app";

/** The app's plain Google Play page: for rating the app and for sharing it with someone. */
export const PLAY_LISTING_URL = `https://play.google.com/store/apps/details?id=${PLAY_PACKAGE}`;

/** Where feedback goes. */
export const FEEDBACK_EMAIL = "ai.rohinicorp@gmail.com";

/** The app's Google Play page. The clinic's code rides along as the install referrer, so a future release can read
 * it on first launch; until then the patient types the code printed on the sign. */
export function clinicInstallLink(code: string): string {
  return `https://play.google.com/store/apps/details?id=${PLAY_PACKAGE}&referrer=${encodeURIComponent(`clinic=${code}`)}`;
}

/** A web origin the owner has set up for public pages (for example the page a doctor opens). Absent by default. */
export function publicWebOrigin(raw: string | undefined = process.env.NEXT_PUBLIC_PUBLIC_WEB_ORIGIN): string | null {
  return raw && /^https:\/\/[A-Za-z0-9.-]+(:\d+)?$/.test(raw) ? raw : null;
}

/** Where a link for ANOTHER person can be opened: the configured public web origin, else the page's own origin on a
 * real website, else nothing (inside the app, the page's origin is the phone's own and would be a dead link). */
export function shareOrigin(
  configured: string | null = publicWebOrigin(),
  own: string | null = typeof window === "undefined" ? null : window.location.origin,
): string | null {
  if (configured) return configured;
  if (!own || own === "https://localhost" || own === "capacitor://localhost") return null;
  return own;
}
