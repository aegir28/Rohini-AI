"use client";

import { useEffect, useState } from "react";
import { LoaderCircle, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useAuth } from "@/features/auth/auth-context";
import { buyCreditsEnabled } from "@/features/credits/buy-flag";
import { openCheckout } from "@/features/credits/checkout";
import { onOpenBuyCredits, useCredits } from "@/features/credits/hooks";
import { rupees } from "@/features/credits/money";
import { useUiLang } from "@/features/family/language";
import { cn } from "@/lib/utils";
import { creditsLabel, tcr } from "@/i18n/credits-text";
import { api } from "@/lib/api";
import { invalidateQueries } from "@/lib/use-query";

type Phase = "idle" | "paying" | "confirming" | "done" | "failed" | "pending" | "unavailable";

/** Nothing is rendered (and no payment code runs) in a build that cannot sell credits. */
export function BuyCreditsDialog() {
  return buyCreditsEnabled() ? <BuyCreditsWindow /> : null;
}

/**
 * "Add credits": pick a pack, pay in Razorpay's window, and the server adds the credits once it has verified the
 * payment. The packs and their prices come from the server. The window is closed while the payment window is open (two
 * modal layers fight over focus), and comes back with the result. Nothing here ever adds a credit by itself, and the
 * person only ever sees calm sentences, never a code.
 */
function BuyCreditsWindow() {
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
    try {
      const order = await api.createCreditOrder(pack.id);
      setOpen(false);
      const outcome = await openCheckout(order, { email: user?.email });
      if (outcome.status === "closed") {
        setPhase("idle");
        setOpen(true);
        return;
      }
      setOpen(true);
      if (outcome.status === "failed") {
        setPhase("failed");
        return;
      }
      setPhase("confirming");
      try {
        const paid = await api.confirmCreditPayment(outcome.proof);
        setAdded(paid.added || order.quantity);
        setPhase("done");
      } catch {
        setPhase("pending"); // the payment may still reach us through the provider's own notice
      }
      invalidateQueries();
    } catch (e) {
      setOpen(true);
      setPhase((e as { status?: number }).status === 503 || (e as Error).message === "PAYMENTS_UNAVAILABLE" ? "unavailable" : "failed");
    }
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
