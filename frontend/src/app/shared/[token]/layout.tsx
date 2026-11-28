import type { Metadata } from "next";

// The link itself is the secret: never hand it to another site as a referrer, and keep it out of search indexes.
export const metadata: Metadata = { referrer: "no-referrer", robots: { index: false, follow: false } };

/**
 * Doctors open this link in a browser, never inside the phone app. The app is a static export, so it still needs one
 * placeholder to build; the website renders any token on request.
 */
export function generateStaticParams() {
  return [{ token: "_" }];
}

export default function SharedCaseLayout({ children }: { children: React.ReactNode }) {
  return children;
}
