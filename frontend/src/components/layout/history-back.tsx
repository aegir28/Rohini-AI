"use client";

import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { t } from "@/i18n";

/** Goes back to the screen the person came from (Settings, sign-up); falls back to the start when there is no history. */
export function HistoryBack({ fallback = "/" }: { fallback?: string }) {
  const router = useRouter();
  return (
    <Button
      type="button"
      variant="ghost"
      className="-ml-3 min-h-12"
      onClick={() => (window.history.length > 1 ? router.back() : router.push(fallback))}
    >
      {t("common.back")}
    </Button>
  );
}
