/**
 * Saving the report as a PDF.
 *
 * Website: the print page opens in a new tab and the browser's print dialog ("Save as PDF") makes the file.
 * Phone app: a new tab would open the phone's browser (no sign-in, other colours), and an Android WebView ignores
 * the browser's print call. So in the app the print page opens INSIDE the app (same sign-in, same dark theme around the light
 * page) and hands the page to Android's own print service through `RohiniNative.printPage` (MainActivity.java), whose
 * dialog saves a real PDF or shares it. No plugin and no permission is involved.
 */
export interface NativePrint {
  printPage(jobName: string): void;
}

declare global {
  interface Window {
    RohiniNative?: NativePrint;
  }
}

/** The Android bridge, only inside the phone app. */
export function nativePrint(win: Window | undefined = typeof window === "undefined" ? undefined : window): NativePrint | null {
  const bridge = win?.RohiniNative;
  return bridge && typeof bridge.printPage === "function" ? bridge : null;
}

/** Open the print dialog: Android's in the app, the browser's on the website. */
export function printPage(jobName: string, win: Window = window): void {
  const bridge = nativePrint(win);
  if (bridge) bridge.printPage(jobName);
  else win.print();
}
