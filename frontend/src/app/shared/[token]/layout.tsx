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
