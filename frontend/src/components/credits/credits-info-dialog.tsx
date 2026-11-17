"use client";

import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import type { Lang } from "@/domain/case-report";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { CURRENCIES, useCurrency } from "@/features/credits/currency";
import { onOpenBuyCredits, useCredits } from "@/features/credits/hooks";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { creditsLabel, tcr } from "@/i18n/credits-text";
import { IncludedFeatures } from "./included-features";
import { PartnerCodeForm } from "./partner-code-form";
import { PlanCards } from "./plan-cards";

// Google Play Billing screens exist only in an app build that asks for them (NEXT_PUBLIC_GOOGLE_BILLING=1). In every other
// build these are empty components and the bundler drops the import, so no billing code or text ships.
// (The comparisons are written out each time on purpose: the bundler only drops an import behind a literal comparison.)
const googlePlay = process.env.NEXT_PUBLIC_TARGET === "app" && process.env.NEXT_PUBLIC_GOOGLE_BILLING === "1";
const PlayPlans = process.env.NEXT_PUBLIC_TARGET === "app" && process.env.NEXT_PUBLIC_GOOGLE_BILLING === "1"
  ? dynamic(() => import("./play-plans").then((m) => m.PlayPlans))
  : (() => null) as React.ComponentType<{ lang: Lang }>;
const PlayRestore = process.env.NEXT_PUBLIC_TARGET === "app" && process.env.NEXT_PUBLIC_GOOGLE_BILLING === "1"
  ? dynamic(() => import("./play-plans").then((m) => m.PlayRestore)) : () => null;

/**
 * The phone app's reports sheet. It opens from the drawer, and when a review needs a report and there is none. It shows
 * the balance only. The Android app build (NEXT_PUBLIC_TARGET=app) sells nothing and shows NO price, no plan card, no
 * Buy button, no payment and no link that sends the person to pay somewhere else (paid plans are a second-release task:
 * docs/launch/android-second-release.md). A website build with the buy flag off still shows the plans for information.
 * An app build made with NEXT_PUBLIC_GOOGLE_BILLING=1 adds the Google Play plans (prices from Google Play, never from
 * here); without that flag nothing about buying is shown.
 */
export function CreditsSheet() {
  const lang = useUiLang();
  const credits = useCredits();
  const [currency, changeCurrency] = useCurrency(lang, CURRENCIES);
  const [open, setOpen] = useState(false);
  useEffect(() => onOpenBuyCredits(() => setOpen(true)), []);
  const balance = credits.data?.balance;
  const out = balance !== undefined && balance <= 0;
  const packs = process.env.NEXT_PUBLIC_TARGET === "app" ? [] : (credits.data?.packs ?? []);
  return (
    <>
    <PlayRestore />
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetContent side="bottom" className="mx-auto max-h-[90vh] max-w-lg gap-0 overflow-y-auto p-0" data-testid="credits-sheet">
        <SheetHeader className="space-y-1 p-5 pr-14">
          <SheetTitle className="text-2xl">{balance === undefined ? tcr("credits.soon.title", {}, lang) : creditsLabel(balance, lang)}</SheetTitle>
          <SheetDescription className="text-base text-foreground">
            {out ? ta("state.noCredits", {}, lang) : tcr("credits.soon.title", {}, lang)}
          </SheetDescription>
        </SheetHeader>
        {packs.length > 0 && (
          <div className="space-y-3 px-5 pb-2">
            <p className="text-sm text-muted-foreground">
              {tcr("plan.currency.line", { name: tcr(`plan.currency.${currency}`, {}, lang) }, lang)}
              {CURRENCIES.length > 1 && (
                <>
                  {" · "}
                  <button type="button" onClick={changeCurrency} className="text-foreground underline underline-offset-4">
                    {tcr("plan.currency.change", {}, lang)}
                  </button>
                </>
              )}
            </p>
            <PlanCards packs={packs} currency={currency} lang={lang} />
            <IncludedFeatures lang={lang} web={false} />
          </div>
        )}
        {googlePlay && open && <PlayPlans lang={lang} />}
        {!googlePlay && <p className="px-5 pt-2 text-base text-muted-foreground">{tcr("credits.soon.explain", {}, lang)}</p>}
        <div className="px-5">
          <PartnerCodeForm lang={lang} />
        </div>
        <div className="p-5">
          <Button size="lg" className="h-12 w-full rounded-full" onClick={() => setOpen(false)}>
            {tcr("credits.close", {}, lang)}
          </Button>
        </div>
      </SheetContent>
    </Sheet>
    </>
  );
}
