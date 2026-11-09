"use client";

import { useState } from "react";
import { Phone, ShieldAlert } from "lucide-react";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { EMERGENCY_NUMBERS } from "@/config/brand";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { cn } from "@/lib/utils";

/**
 * The disclaimer and 112 / 108, one tap away on every screen (rule 5 of the spec). A small button for the header; it opens
 * a bottom sheet with the two numbers as call buttons and a plain statement of what Rohini AI is not.
 */
export function SafetyButton({ className }: { className?: string }) {
  const [open, setOpen] = useState(false);
  const lang = useUiLang();
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label={ta("safety.open", {}, lang)}
        data-testid="safety-button"
        className={cn(
          "inline-flex h-10 min-w-10 items-center justify-center gap-1.5 rounded-full px-2 text-sm font-medium text-urgent hover:bg-urgent-soft focus-visible:outline-2 focus-visible:outline-ring",
          className,
        )}
      >
        <ShieldAlert aria-hidden className="size-5" />
        <span className="hidden sm:inline">{EMERGENCY_NUMBERS.join(" / ")}</span>
      </button>
      <SafetySheet open={open} onOpenChange={setOpen} />
    </>
  );
}

export function SafetySheet({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const lang = useUiLang();
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="bottom" className="mx-auto max-w-lg gap-0 p-0" data-testid="safety-sheet">
        <SheetHeader className="p-5 pr-14">
          <SheetTitle className="text-2xl">{ta("safety.title", {}, lang)}</SheetTitle>
          <SheetDescription className="text-base text-foreground">{ta("safety.call", {}, lang)}</SheetDescription>
        </SheetHeader>
        <div className="flex flex-wrap gap-3 px-5">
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
        <p className="p-5 text-base text-muted-foreground">{ta("safety.what", {}, lang)}</p>
      </SheetContent>
    </Sheet>
  );
}
