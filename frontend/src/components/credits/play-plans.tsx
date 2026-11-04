"use client";

import { useEffect, useState } from "react";
import { LoaderCircle, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Lang } from "@/domain/case-report";
import { playBilling, type PlayProductInfo } from "@/features/credits/google-play-bridge";
import { googlePlayProvider, restorePlayPurchases } from "@/features/credits/google-play-provider";
import { useCredits } from "@/features/credits/hooks";
import { tpl } from "@/i18n/credits-play-text";
import { planWord, reportsText, tcr } from "@/i18n/credits-text";
import { cn } from "@/lib/utils";
import { invalidateQueries } from "@/lib/use-query";
import { POPULAR_PACK } from "./plan-cards";

type Phase = "idle" | "paying" | "done" | "closed" | "pending" | "failed" | "unavailable";

/**
 * Finishes any purchase Google still holds as unconsumed, once, when the app starts. Silent: if something was added the
 * balance just goes up. Mounted by the reports sheet only in a Google Play build.
 */
export function PlayRestore() {
  useEffect(() => {
    let cancelled = false;
    void restorePlayPurchases().then((added) => {
      if (!cancelled && added > 0) invalidateQueries();
    });
    return () => {
      cancelled = true;
    };
  }, []);
  return null;
}

/**
 * The plans inside the reports sheet of a Google Play build: Single, Family (Most popular) and Care. The price on each
 * card is the text Google Play gives for the person's country; no price is written in the app. Buying opens Google's own
 * payment screen. The words are "reports", never "credits".
 */
export function PlayPlans({ lang }: { lang: Lang }) {
  const credits = useCredits();
  const play = credits.data?.play;
  const packs = credits.data?.packs ?? [];
  const [prices, setPrices] = useState<PlayProductInfo[] | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [added, setAdded] = useState(0);
  const productIds = play?.products.map((p) => p.productId).join(",") ?? "";

  useEffect(() => {
    if (!productIds) return;
    let cancelled = false;
    void playBilling.products(productIds.split(",")).then((found) => {
      if (!cancelled) setPrices(found);
    });
    return () => {
      cancelled = true;
    };
  }, [productIds]);

  if (!play) return null;
  const rows = play.products
    .map((product) => ({
      product,
      pack: packs.find((p) => p.id === product.packId),
      price: prices?.find((p) => p.productId === product.productId)?.price,
    }))
    .filter((r): r is typeof r & { price: string } => r.price !== undefined)
    .sort((a, b) => a.product.credits - b.product.credits);
  const busy = phase === "paying";

  const buy = async (productId: string) => {
    setPhase("paying");
    const result = await googlePlayProvider.purchase({ packId: "", currency: "INR", playProductId: productId, playAccountId: play.accountId });
    if (result.status === "paid") {
      setAdded(result.added);
      return setPhase("done");
    }
    setPhase(result.status === "closed" ? "closed" : result.status === "pending" ? "pending" : result.status === "unavailable" ? "unavailable" : "failed");
  };

  const message: Partial<Record<Phase, string>> = {
    paying: tpl("play.paying", {}, lang),
    done: added === 1 ? tpl("play.done.one", {}, lang) : tpl("play.done.many", { n: added }, lang),
    pending: tpl("play.pending", {}, lang),
    failed: tpl("play.failed", {}, lang),
    unavailable: tpl("play.unavailable", {}, lang),
  };

  if (prices === null) {
    return (
      <p role="status" className="flex items-center gap-2 px-5 pb-2 text-sm text-muted-foreground">
        <LoaderCircle aria-hidden className="size-4 animate-spin motion-reduce:animate-none" />
        {tpl("play.loading", {}, lang)}
      </p>
    );
  }
  if (rows.length === 0) {
    return <p role="alert" className="px-5 pb-2 text-sm text-muted-foreground">{tpl("play.unavailable", {}, lang)}</p>;
  }
  return (
    <div className="space-y-3 px-5 pb-2" data-testid="play-plans">
      <h3 className="font-heading text-lg font-semibold">{tpl("play.title", {}, lang)}</h3>
      <ul className="grid gap-3">
        {rows.map(({ product, pack, price }) => {
          const popular = product.packId === POPULAR_PACK;
          const name = planWord(product.packId, "name", pack?.label ?? "", lang);
          return (
            <li key={product.productId} className="relative" data-testid={`play-plan-${product.packId}`}>
              {popular && (
                <span className="absolute -top-2.5 left-4 z-10 rounded-full bg-primary px-2.5 py-0.5 text-xs font-medium text-primary-foreground">
                  {tcr("plan.popular", {}, lang)}
                </span>
              )}
              <article className={cn("flex items-center justify-between gap-3 rounded-2xl border bg-card p-4 text-card-foreground", popular && "border-primary ring-1 ring-primary")}>
                <div className="min-w-0">
                  <h4 className="font-heading text-base font-semibold">{name}</h4>
                  <p className="text-sm font-medium">{reportsText(product.credits, lang)}</p>
                  <p className="text-sm text-muted-foreground">{tcr("plan.oneTime", {}, lang)}</p>
                </div>
                <div className="flex shrink-0 flex-col items-end gap-2">
                  <p className="text-xl font-semibold tabular-nums">{price}</p>
                  <Button type="button" className="rounded-full" disabled={busy} aria-label={`${tpl("play.buy", {}, lang)} ${name}`} onClick={() => void buy(product.productId)}>
                    {tpl("play.buy", {}, lang)}
                  </Button>
                </div>
              </article>
            </li>
          );
        })}
      </ul>
      {phase !== "idle" && phase !== "closed" && message[phase] && (
        <p role={phase === "failed" || phase === "unavailable" || phase === "pending" ? "alert" : "status"} className="flex items-center gap-2 text-sm text-muted-foreground">
          {busy && <LoaderCircle aria-hidden className="size-4 animate-spin motion-reduce:animate-none" />}
          {message[phase]}
        </p>
      )}
      <p className="flex items-start gap-2 text-xs text-muted-foreground">
        <ShieldCheck aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />
        {tpl("play.secure", {}, lang)}
      </p>
    </div>
  );
}
