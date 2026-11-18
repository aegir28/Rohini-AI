import { SEND_PLACEHOLDER } from "@/lib/send-paths";

/** The phone app is a static export: this page is built once under a placeholder and the code is read from the address. */
export function generateStaticParams() {
  return [{ code: SEND_PLACEHOLDER }];
}

export default function SendCodeLayout({ children }: { children: React.ReactNode }) {
  return children;
}
