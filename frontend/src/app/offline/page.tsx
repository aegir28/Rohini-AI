import type { Metadata } from "next";
import { t } from "@/i18n";
import { RetryButton } from "./retry-button";

export const metadata: Metadata = { title: "Offline", robots: { index: false } };

export default function OfflinePage() {
  return (
    <main id="main" className="mx-auto flex min-h-[60dvh] max-w-xl flex-col items-center justify-center gap-5 px-4 text-center">
      <p className="text-lg text-muted-foreground">{t("offline.message")}</p>
      <RetryButton />
    </main>
  );
}
