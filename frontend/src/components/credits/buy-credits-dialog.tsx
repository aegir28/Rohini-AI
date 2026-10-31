"use client";

import { useEffect, useState } from "react";
import { LoaderCircle, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useAuth } from "@/features/auth/auth-context";
import { razorpayProvider } from "@/features/credits/razorpay-provider";
import { onOpenBuyCredits, useCredits } from "@/features/credits/hooks";
import { rupees } from "@/features/credits/money";
import { useUiLang } from "@/features/family/language";
import { cn } from "@/lib/utils";
import { creditsLabel } from "@/i18n/credits-text";
import { tcb as tcr } from "@/i18n/credits-buy-text";

type Phase = "idle" | "paying" | "confirming" | "done" | "failed" | "pending" | "unavailable";

/**
 * "Add credits": pick a pack, pay in Razorpay's window, and the server adds the credits once it has verified the
 * payment. The packs and their prices come from the server. The window is closed while the payment window is open (two
 * modal layers fight over focus), and comes back with the result. Nothing here ever adds a credit by itself, and the
 * person only ever sees calm sentences, never a code.
 */
export function BuyCreditsDialog() {
  const { user } = useAuth();
  const credits = useCredits();
  const lang = useUiLang();
  const [open, setOpen] = useState(false);
  const [picked, setPicked] = useState<string | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [added, setAdded] = useState(0);

  useEffect(() => onOpenBuyCredits(() => { setPhase("idle"); setOpen(true); }), []);

  const packs = credits.data?.packs ?? [];
  const pack = packs.find((p) => p.id === picked) ?? packs[0];
  const cannotBuy = credits.data !== undefined && (credits.data.canBuy === false || packs.length === 0);
  const busy = phase === "paying" || phase === "confirming";

  const pay = async () => {
    if (!pack) return;
    setPhase("paying");
    const result = await razorpayProvider.purchase({
      packId: pack.id,
      email: user?.email,
      onExternalWindow: (windowOpen) => setOpen(!windowOpen),
    });
    setOpen(true);
    if (result.status === "closed") return setPhase("idle");
    if (result.status === "paid") {
      setAdded(result.added);
      return setPhase("done");
    }
    setPhase(result.status);
  };

  const message: Partial<Record<Phase, string>> = {
    paying: tcr("credits.paying", {}, lang),
    confirming: tcr("credits.confirming", {}, lang),
    done: tcr("credits.done", { n: added }, lang),
    failed: tcr("credits.failed", {}, lang),
    pending: tcr("credits.pending", {}, lang),
    unavailable: tcr("credits.unavailable", {}, lang),
  };
  const shown: Phase = cannotBuy && phase === "idle" ? "unavailable" : phase;

  return (
    <Dialog open={open} onOpenChange={(v) => !busy && setOpen(v)}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="font-heading text-xl">{tcr("credits.title", {}, lang)}</DialogTitle>
          <DialogDescription>{tcr("credits.explain", {}, lang)}</DialogDescription>
        </DialogHeader>

        {phase === "done" ? (
          <p role="status" className="rounded-2xl bg-accent/50 p-4 text-base font-medium">{message.done}</p>
        ) : (
          <div className="space-y-4">
            {credits.data?.balance === 0 && phase === "idle" && !cannotBuy && (
              <p role="status" className="text-sm font-medium">{tcr("credits.addToContinue", {}, lang)}</p>
            )}
            {packs.length > 0 && (
              <div role="radiogroup" aria-label={tcr("credits.choose", {}, lang)} className="space-y-2">
                {packs.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    role="radio"
                    aria-checked={pack?.id === p.id}
                    disabled={busy}
                    onClick={() => setPicked(p.id)}
                    className={cn(
                      "flex w-full items-center justify-between gap-4 rounded-2xl border p-3 text-left transition-colors",
                      pack?.id === p.id ? "border-primary bg-accent/40" : "hover:bg-accent/20",
                    )}
                  >
                    <span className="text-sm font-medium">{lang === "en" ? p.label : creditsLabel(p.credits, lang)}</span>
                    <span className="text-sm tabular-nums text-muted-foreground">₹{rupees(p.pricePaise)}</span>
                  </button>
                ))}
              </div>
            )}
            {shown !== "idle" && message[shown] && (
              <p role={shown === "failed" || shown === "unavailable" || shown === "pending" ? "alert" : "status"} className="flex items-center gap-2 text-sm text-muted-foreground">
                {busy && <LoaderCircle aria-hidden className="size-4 animate-spin motion-reduce:animate-none" />}
                {message[shown]}
              </p>
            )}
            <Button size="lg" className="h-12 w-full rounded-2xl" onClick={pay} disabled={busy || cannotBuy || !pack}>
              {tcr("credits.pay", { total: pack ? rupees(pack.pricePaise) : "" }, lang)}
            </Button>
            <p className="flex items-start gap-2 text-xs text-muted-foreground">
              <ShieldCheck aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />
              {tcr("credits.secure", {}, lang)}
            </p>
          </div>
        )}
        {phase === "done" && (
          <Button size="lg" className="h-12 rounded-2xl" onClick={() => setOpen(false)}>{tcr("credits.close", {}, lang)}</Button>
        )}
      </DialogContent>
    </Dialog>
  );
}
