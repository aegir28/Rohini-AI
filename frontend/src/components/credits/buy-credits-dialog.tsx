"use client";

import { useEffect, useState } from "react";
import { LoaderCircle, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useAuth } from "@/features/auth/auth-context";
import { CURRENCIES, useCurrency } from "@/features/credits/currency";
import { razorpayProvider } from "@/features/credits/razorpay-provider";
import { onOpenBuyCredits, useCredits } from "@/features/credits/hooks";
import { useUiLang } from "@/features/family/language";
import { tcr } from "@/i18n/credits-text";
import { tcb } from "@/i18n/credits-buy-text";
import { IncludedFeatures } from "./included-features";
import { PartnerCodeForm } from "./partner-code-form";
import { PlanCards } from "./plan-cards";

type Phase = "idle" | "paying" | "confirming" | "done" | "failed" | "pending" | "unavailable" | "currency_unavailable";

/**
 * The website's "Choose a plan" window: four plan cards with one-time prices in rupees or dollars, a Buy button on each
 * paid plan, and Razorpay's window for paying. The packs and their prices come from the server; the server adds the
 * reports only after it has verified the payment. Nothing here ever adds a report by itself, and the person only ever
 * sees calm sentences, never a code or a provider's words. (The phone app mounts the information sheet instead.)
 */
export function BuyCreditsDialog() {
  const { user } = useAuth();
  const credits = useCredits();
  const lang = useUiLang();
  const [currency, changeCurrency] = useCurrency(lang, CURRENCIES);
  const [open, setOpen] = useState(false);
  const [phase, setPhase] = useState<Phase>("idle");
  const [added, setAdded] = useState(0);

  useEffect(() => onOpenBuyCredits(() => { setPhase("idle"); setOpen(true); }), []);

  const packs = credits.data?.packs ?? [];
  const cannotBuy = credits.data !== undefined && (credits.data.canBuy === false || packs.length === 0);
  const busy = phase === "paying" || phase === "confirming";

  const buy = async (packId: string) => {
    setPhase("paying");
    const result = await razorpayProvider.purchase({
      packId,
      currency,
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
    paying: tcb("credits.paying", {}, lang),
    confirming: tcb("credits.confirming", {}, lang),
    failed: tcb("credits.failed", {}, lang),
    pending: tcb("credits.pending", {}, lang),
    unavailable: tcb("credits.unavailable", {}, lang),
    currency_unavailable: tcb("credits.currencyUnavailable", {}, lang),
  };
  const shown: Phase = cannotBuy && phase === "idle" ? "unavailable" : phase;
  const isAlert = shown === "failed" || shown === "unavailable" || shown === "pending" || shown === "currency_unavailable";
  const done = added === 1 ? tcb("credits.done.one", {}, lang) : tcb("credits.done.many", { n: added }, lang);

  return (
    <Dialog open={open} onOpenChange={(v) => !busy && setOpen(v)}>
      <DialogContent className="max-h-[92vh] overflow-y-auto sm:max-w-4xl">
        <DialogHeader>
          <DialogTitle className="font-heading text-xl">{tcb("credits.title", {}, lang)}</DialogTitle>
          <DialogDescription>{tcb("credits.explain", {}, lang)}</DialogDescription>
        </DialogHeader>

        {phase === "done" ? (
          <>
            <p role="status" className="rounded-2xl bg-accent/50 p-4 text-base font-medium">{done}</p>
            <Button size="lg" className="h-12 rounded-2xl" onClick={() => setOpen(false)}>{tcr("credits.close", {}, lang)}</Button>
          </>
        ) : (
          <div className="space-y-4">
            {credits.data?.balance === 0 && phase === "idle" && !cannotBuy && (
              <p role="status" className="text-sm font-medium">{tcb("credits.empty", {}, lang)}</p>
            )}
            <p className="text-sm text-muted-foreground">
              {tcr("plan.currency.line", { name: tcr(`plan.currency.${currency}`, {}, lang) }, lang)}
              {CURRENCIES.length > 1 && (
                <>
                  {" · "}
                  <button type="button" onClick={changeCurrency} disabled={busy} className="text-foreground underline underline-offset-4 disabled:opacity-50">
                    {tcr("plan.currency.change", {}, lang)}
                  </button>
                </>
              )}
            </p>
            {packs.length > 0 && (
              <PlanCards
                packs={packs}
                currency={currency}
                lang={lang}
                onBuy={buy}
                buyLabel={tcb("credits.buy", {}, lang)}
                disabled={busy || cannotBuy}
              />
            )}
            {packs.length > 0 && <IncludedFeatures lang={lang} web />}
            {!cannotBuy && <PartnerCodeForm lang={lang} />}
            {shown !== "idle" && message[shown] && (
              <p role={isAlert ? "alert" : "status"} className="flex items-center gap-2 text-sm text-muted-foreground">
                {busy && <LoaderCircle aria-hidden className="size-4 animate-spin motion-reduce:animate-none" />}
                {message[shown]}
              </p>
            )}
            {currency === "INR" && <p className="text-xs text-muted-foreground">{tcb("credits.gst", {}, lang)}</p>}
            <p className="flex items-start gap-2 text-xs text-muted-foreground">
              <ShieldCheck aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />
              {tcb("credits.secure", {}, lang)}
            </p>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
