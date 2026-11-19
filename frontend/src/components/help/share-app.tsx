"use client";

import { useState } from "react";
import { Check, Copy, MessageCircle, Share2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { useUiLang } from "@/features/family/language";
import { thp } from "@/i18n/help-text";
import { PLAY_LISTING_URL } from "@/lib/links";

/**
 * "Share Rohini AI": the Google Play address, never the phone's own address. A phone's built-in share sheet when it has one,
 * WhatsApp (where most families in India share things) and a plain copy. Nothing about the person is shared.
 */
export function ShareAppSheet({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const lang = useUiLang();
  const [copied, setCopied] = useState(false);
  const text = thp("share.text", { link: PLAY_LISTING_URL }, lang);
  const canShare = typeof navigator !== "undefined" && typeof navigator.share === "function";
  const action =
    "inline-flex h-12 w-full items-center justify-center gap-2 rounded-2xl border bg-card px-4 text-base font-medium hover:bg-card-raised focus-visible:outline-2 focus-visible:outline-ring";
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="bottom" className="mx-auto max-h-[92dvh] max-w-lg gap-0 p-0" data-testid="share-sheet">
        <SheetHeader className="space-y-1 p-5 pr-14">
          <SheetTitle className="text-2xl">{thp("share.title", {}, lang)}</SheetTitle>
          <SheetDescription className="text-base text-foreground">{text}</SheetDescription>
        </SheetHeader>
        <div className="space-y-2 px-5 pb-6">
          {canShare && (
            <Button
              type="button"
              variant="outline"
              className={action}
              onClick={() => void navigator.share({ title: "Rohini AI", text, url: PLAY_LISTING_URL }).catch(() => undefined)}
            >
              <Share2 aria-hidden className="size-5" /> {thp("share.native", {}, lang)}
            </Button>
          )}
          <a href={`https://wa.me/?text=${encodeURIComponent(text)}`} target="_blank" rel="noreferrer" className={action} data-testid="share-whatsapp">
            <MessageCircle aria-hidden className="size-5" /> {thp("share.whatsapp", {}, lang)}
          </a>
          <Button
            type="button"
            variant="outline"
            className={action}
            data-testid="share-copy"
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(PLAY_LISTING_URL);
                setCopied(true);
                setTimeout(() => setCopied(false), 2000);
              } catch {
                /* the link is in the text above, so it can still be selected by hand */
              }
            }}
          >
            {copied ? <Check aria-hidden className="size-5" /> : <Copy aria-hidden className="size-5" />}
            {copied ? thp("share.copied", {}, lang) : thp("share.copy", {}, lang)}
          </Button>
        </div>
      </SheetContent>
    </Sheet>
  );
}
