"use client";

import { useState } from "react";
import { RotateCcw } from "lucide-react";
import { SettingsRow } from "@/components/settings/settings-row";
import type { Lang } from "@/domain/case-report";
import { restorePlayPurchases } from "@/features/credits/google-play-provider";
import { tpl } from "@/i18n/credits-play-text";
import { invalidateQueries } from "@/lib/use-query";

/**
 * "Restore purchases": asks Google Play for any purchase it still holds as unfinished and sends it to the server, which
 * adds the reports once per purchase. Safe to tap again and again. Only mounted in a Google Play build.
 */
export function RestorePurchasesRow({ lang }: { lang: Lang }) {
  const [state, setState] = useState<{ phase: "idle" | "busy" | "done"; added: number }>({ phase: "idle", added: 0 });
  const restore = async () => {
    if (state.phase === "busy") return;
    setState({ phase: "busy", added: 0 });
    const added = await restorePlayPurchases().catch(() => 0);
    if (added > 0) invalidateQueries();
    setState({ phase: "done", added });
  };
  const status =
    state.phase === "busy"
      ? tpl("play.restore.busy", {}, lang)
      : state.phase === "done"
        ? state.added > 0
          ? tpl("play.restore.done", { n: state.added }, lang)
          : tpl("play.restore.none", {}, lang)
        : undefined;
  return <SettingsRow icon={RotateCcw} label={tpl("play.restore", {}, lang)} value={status} onClick={() => void restore()} testId="restore-purchases" />;
}
