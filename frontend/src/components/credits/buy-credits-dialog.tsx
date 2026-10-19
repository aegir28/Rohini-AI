"use client";

import { useEffect, useState } from "react";
import { LoaderCircle, Minus, Plus, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useAuth } from "@/features/auth/auth-context";
import { openCheckout } from "@/features/credits/checkout";
import { onOpenBuyCredits, useCredits } from "@/features/credits/hooks";
import { useUiLang } from "@/features/family/language";
import { tcr } from "@/i18n/credits-text";
import { api } from "@/lib/api";
import { invalidateQueries } from "@/lib/use-query";

type Phase = "idle" | "paying" | "confirming" | "done" | "failed" | "pending" | "unavailable";

/**
 * "Add credits": pick how many, pay in Razorpay's window, and the server adds them once it has verified the payment.
 * The window is closed while the payment window is open (two modal layers fight over focus), and comes back with the
 * result. Nothing here ever adds a credit by itself.
 */
export function BuyCreditsDialog() {
  const { user } = useAuth();
  const credits = useCredits();
  const lang = useUiLang();
  const [open, setOpen] = useState(false);
  const [quantity, setQuantity] = useState(1);
  const [phase, setPhase] = useState<Phase>("idle");
  const [added, setAdded] = useState(0);

  useEffect(() => onOpenBuyCredits(() => { setPhase("idle"); setOpen(true); }), []);

  const price = credits.data?.priceInr ?? 50;
  const max = credits.data?.maxPerOrder ?? 20;
  const total = price * quantity;
  const busy = phase === "paying" || phase === "confirming";

  const pay = async () => {
    setPhase("paying");
    try {
      const order = await api.createCreditOrder(quantity);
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
        setAdded(paid.added || quantity);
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
            <div className="flex items-center justify-between gap-4 rounded-2xl border p-3">
              <div>
                <p className="text-sm font-medium">{tcr("credits.quantity", {}, lang)}</p>
                <p className="text-sm text-muted-foreground">{tcr("credits.price", { price }, lang)}</p>
              </div>
              <div className="flex items-center gap-2">
                <Button type="button" variant="outline" size="icon" aria-label={tcr("credits.minus", {}, lang)} disabled={busy || quantity <= 1} onClick={() => setQuantity((q) => Math.max(1, q - 1))}>
                  <Minus aria-hidden className="size-4" />
                </Button>
                <output aria-live="polite" className="w-8 text-center text-lg font-semibold tabular-nums">{quantity}</output>
                <Button type="button" variant="outline" size="icon" aria-label={tcr("credits.plus", {}, lang)} disabled={busy || quantity >= max} onClick={() => setQuantity((q) => Math.min(max, q + 1))}>
                  <Plus aria-hidden className="size-4" />
                </Button>
              </div>
            </div>
            {phase !== "idle" && message[phase] && (
              <p role={phase === "failed" || phase === "unavailable" || phase === "pending" ? "alert" : "status"} className="flex items-center gap-2 text-sm text-muted-foreground">
                {busy && <LoaderCircle aria-hidden className="size-4 animate-spin motion-reduce:animate-none" />}
                {message[phase]}
              </p>
            )}
            <Button size="lg" className="h-12 w-full rounded-2xl" onClick={pay} disabled={busy || credits.data?.canBuy === false}>
              {tcr("credits.pay", { total }, lang)}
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
