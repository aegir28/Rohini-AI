"use client";

import { Phone, Siren } from "lucide-react";
import { EMERGENCY_NUMBERS } from "@/config/brand";
import type { Lang } from "@/domain/case-report";
import type { SafetyCheckResult } from "@/domain/types";
import { t } from "@/i18n";
import { ta } from "@/i18n/app-text";

/**
 * Shown in the thread when the person's words mention danger signs. A calm card, not a wall: call 112 or 108 now, or
 * "Continue anyway". Nothing has been sent and no case exists until they choose.
 */
export function SafetyCard({
  result,
  lang,
  onContinue,
  busy,
}: {
  result: Pick<SafetyCheckResult, "category">;
  lang: Lang;
  onContinue: () => void;
  busy?: boolean;
}) {
  return (
    <section role="alert" aria-labelledby="safety-card-title" data-testid="safety-card" className="space-y-4 rounded-xl border-2 border-urgent/40 bg-urgent-soft p-5">
      <div className="flex items-start gap-3">
        <span className="grid size-10 shrink-0 place-items-center rounded-full bg-urgent text-urgent-foreground">
          <Siren aria-hidden className="size-5" />
        </span>
        <div className="space-y-1">
          <h2 id="safety-card-title" className="text-xl text-ink">{ta("safety.card.title", {}, lang)}</h2>
          <p className="text-base">{ta("safety.card.body", {}, lang)}</p>
          {result.category === "self_harm" && <p className="text-base font-medium">{t("urgent.suicide")}</p>}
        </div>
      </div>
      <div className="flex flex-wrap gap-3">
        {EMERGENCY_NUMBERS.map((n) => (
          <a
            key={n}
            href={`tel:${n}`}
            className="inline-flex h-12 min-w-36 flex-1 items-center justify-center gap-2 rounded-full bg-urgent px-6 text-base font-medium text-urgent-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          >
            <Phone aria-hidden className="size-5" /> {ta("safety.callNow", { n }, lang)}
          </a>
        ))}
      </div>
      <div className="space-y-1">
        <button
          type="button"
          onClick={onContinue}
          disabled={busy}
          className="inline-flex h-12 items-center rounded-full border border-border-strong bg-card px-6 text-base font-medium hover:bg-card-raised focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60"
        >
          {ta("safety.card.continue", {}, lang)}
        </button>
        <p className="text-sm text-muted-foreground">{ta("safety.card.note", {}, lang)}</p>
      </div>
    </section>
  );
}
