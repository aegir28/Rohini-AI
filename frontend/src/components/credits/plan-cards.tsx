"use client";

import type { Lang } from "@/domain/case-report";
import type { CreditPack } from "@/domain/types";
import { Button } from "@/components/ui/button";
import { formatMoney, perReport, type Currency } from "@/features/credits/currency";
import { cn } from "@/lib/utils";
import { planWord, reportsText, tcr } from "@/i18n/credits-text";

/** The plan that carries the "Most popular" badge. */
export const POPULAR_PACK = "pack_5";

interface PlanCardsProps {
  packs: CreditPack[];
  currency: Currency;
  lang: Lang;
  /** Given: each paid plan has a Buy button. Absent: the cards are information only (the phone app sells nothing). */
  onBuy?: (packId: string) => void;
  /** The word on the button ("Buy"); only used with `onBuy`. */
  buyLabel?: string;
  /** Disables the Buy buttons (a payment is in progress, or buying is off). */
  disabled?: boolean;
}

/**
 * The plans in one row (stacked on a phone): Free, then each paid plan with its fixed price in the chosen currency.
 * Nothing here knows a price; they come from the server. Prices are one-time payments (no subscription).
 */
export function PlanCards({ packs, currency, lang, onBuy, buyLabel, disabled }: PlanCardsProps) {
  const paid = [...packs].sort((a, b) => a.credits - b.credits);
  return (
    <div className="@container">
      <ul className="grid gap-3 @xl:grid-cols-2 @3xl:grid-cols-4" data-testid="plan-cards">
        <li className="flex min-w-0" data-testid="plan-free">
          <article className="flex w-full min-w-0 flex-col rounded-2xl border bg-card p-4 text-card-foreground">
            <h3 className="font-heading text-lg font-semibold">{tcr("plan.free.name", {}, lang)}</h3>
            <p className="text-sm text-muted-foreground">{tcr("plan.free.tag", {}, lang)}</p>
            <p className="mt-4 text-3xl font-semibold tabular-nums">{formatMoney(0, currency)}</p>
            <p className="mt-3 text-sm font-medium">{tcr("plan.free.detail", {}, lang)}</p>
            <Button type="button" variant="outline" disabled className="mt-auto w-full rounded-full">
              {tcr("credits.included", {}, lang)}
            </Button>
          </article>
        </li>
        {paid.map((pack) => {
          const minor = pack.prices[currency];
          const name = planWord(pack.id, "name", pack.label, lang);
          const tag = planWord(pack.id, "tag", "", lang);
          const popular = pack.id === POPULAR_PACK;
          return (
            <li key={pack.id} className="relative flex min-w-0" data-testid={`plan-${pack.id}`}>
              {popular && (
                <span className="absolute -top-2.5 left-4 z-10 rounded-full bg-primary px-2.5 py-0.5 text-xs font-medium text-primary-foreground">
                  {tcr("plan.popular", {}, lang)}
                </span>
              )}
              <article
                className={cn(
                  "flex w-full min-w-0 flex-col rounded-2xl border bg-card p-4 text-card-foreground",
                  popular && "border-primary ring-1 ring-primary",
                )}
              >
                <h3 className="font-heading text-lg font-semibold">{name}</h3>
                {tag && <p className="text-sm text-muted-foreground">{tag}</p>}
                <p className="mt-4 text-3xl font-semibold tabular-nums">{formatMoney(minor, currency)}</p>
                <p className="text-sm text-muted-foreground">{tcr("plan.oneTime", {}, lang)}</p>
                <p className="mt-3 text-sm font-medium">{reportsText(pack.credits, lang)}</p>
                {pack.credits > 1 && (
                  <p className="text-sm text-muted-foreground">
                    {tcr("plan.perReport", { price: perReport(minor, pack.credits, currency) }, lang)}
                  </p>
                )}
                {onBuy && (
                  <Button
                    type="button"
                    className="mt-4 w-full rounded-full"
                    disabled={disabled}
                    aria-label={`${buyLabel ?? "Buy"} ${name}`}
                    onClick={() => onBuy(pack.id)}
                  >
                    {buyLabel ?? "Buy"}
                  </Button>
                )}
              </article>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
