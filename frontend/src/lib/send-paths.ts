import { IS_APP } from "./case-paths";

/** Placeholder segment the phone app's static export uses in place of the clinic code (same idea as case pages). */
export const SEND_PLACEHOLDER = "_";

/** Where a patient goes to send a case to the clinic with this code. The app carries the code after the question mark. */
export function sendHref(code: string, app: boolean = IS_APP): string {
  return app ? `/send/${SEND_PLACEHOLDER}/?code=${encodeURIComponent(code)}` : `/send/${code}`;
}
