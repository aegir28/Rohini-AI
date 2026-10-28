"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { onOpenBuyCredits } from "@/features/credits/hooks";
import { useUiLang } from "@/features/family/language";
import { tcr } from "@/i18n/credits-text";

/** The phone app's answer when an analysis needs a credit: calm, no price, no payment. */
export function CreditsInfoDialog() {
  const lang = useUiLang();
  const [open, setOpen] = useState(false);
  useEffect(() => onOpenBuyCredits(() => setOpen(true)), []);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="font-heading text-xl">{tcr("credits.soon.title", {}, lang)}</DialogTitle>
          <DialogDescription>{tcr("credits.soon.explain", {}, lang)}</DialogDescription>
        </DialogHeader>
        <Button size="lg" className="h-12 rounded-2xl" onClick={() => setOpen(false)}>{tcr("credits.close", {}, lang)}</Button>
      </DialogContent>
    </Dialog>
  );
}
