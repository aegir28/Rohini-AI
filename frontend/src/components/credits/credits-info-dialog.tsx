"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { onOpenBuyCredits, useCredits } from "@/features/credits/hooks";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { creditsLabel, tcr } from "@/i18n/credits-text";

/**
 * The phone app's credits sheet. It opens from the drawer, and when a review needs a credit and there is none. It shows
 * the balance and, when the balance is empty, that the case is saved. The app sells nothing inside itself (Google Play
 * Billing replaces the website's payment window before release), so there is no price and no payment here.
 */
export function CreditsSheet() {
  const lang = useUiLang();
  const credits = useCredits();
  const [open, setOpen] = useState(false);
  useEffect(() => onOpenBuyCredits(() => setOpen(true)), []);
  const balance = credits.data?.balance;
  const out = balance !== undefined && balance <= 0;
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetContent side="bottom" className="mx-auto max-w-lg gap-0 p-0" data-testid="credits-sheet">
        <SheetHeader className="space-y-1 p-5 pr-14">
          <SheetTitle className="text-2xl">{balance === undefined ? tcr("credits.soon.title", {}, lang) : creditsLabel(balance, lang)}</SheetTitle>
          <SheetDescription className="text-base text-foreground">
            {out ? ta("state.noCredits", {}, lang) : tcr("credits.soon.title", {}, lang)}
          </SheetDescription>
        </SheetHeader>
        <p className="px-5 text-base text-muted-foreground">{tcr("credits.soon.explain", {}, lang)}</p>
        <div className="p-5">
          <Button size="lg" className="h-12 w-full rounded-full" onClick={() => setOpen(false)}>
            {tcr("credits.close", {}, lang)}
          </Button>
        </div>
      </SheetContent>
    </Sheet>
  );
}
