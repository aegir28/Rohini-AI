import { api } from "@/lib/api";
import { invalidateQueries } from "@/lib/use-query";
import { playBilling } from "./google-play-bridge";
import type { PaymentProvider, PurchaseResult } from "./payment-provider";

/**
 * Sends one Google Play purchase to the server and, only when the server confirms it, tells Google the purchase is
 * finished. If anything fails nothing is lost: Google keeps the purchase unconsumed and `restorePlayPurchases` sends
 * it again on the next start (the server adds the reports once per purchase).
 */
export async function reportPurchase(productId: string, token: string): Promise<PurchaseResult> {
  try {
    const done = await api.confirmPlayPurchase(productId, token);
    if (done.status === "pending") return { status: "pending" };
    if (done.status === "cancelled") return { status: "closed" };
    if (!done.consumed) await playBilling.consume(token); // the server could not; ask Google ourselves (harmless if done)
    return { status: "paid", added: done.added };
  } catch (e) {
    const code = (e as { code?: string }).code;
    if (code === "PAYMENT_INVALID") return { status: "failed" };
    const unavailable = (e as { status?: number }).status === 503 || (e as Error).message === "PAYMENTS_UNAVAILABLE";
    return { status: unavailable ? "unavailable" : "pending" }; // a network error: kept safe, retried on the next start
  } finally {
    invalidateQueries();
  }
}

/** On app start: sends every purchase Google still holds unconsumed. Silent; the balance simply updates. */
export async function restorePlayPurchases(): Promise<number> {
  if (!playBilling.available()) return 0;
  let added = 0;
  for (const purchase of await playBilling.unconsumed()) {
    const result = await reportPurchase(purchase.productId, purchase.token);
    if (result.status === "paid") added += result.added;
  }
  return added;
}

/** Buying with Google Play Billing in the Android app. The website has its own provider; this file shares nothing with it. */
export const googlePlayProvider: PaymentProvider = {
  id: "google-play",
  canPurchase: true,
  async purchase({ playProductId, playAccountId }) {
    if (!playProductId || !playAccountId || !playBilling.available()) return { status: "unavailable" };
    const outcome = await playBilling.buy(playProductId, playAccountId);
    switch (outcome.status) {
      case "purchased":
        return reportPurchase(outcome.productId, outcome.token);
      case "cancelled":
        return { status: "closed" };
      case "pending":
        return { status: "pending" };
      case "already_owned": {
        const added = await restorePlayPurchases();
        invalidateQueries();
        return added > 0 ? { status: "paid", added } : { status: "pending" };
      }
      case "unavailable":
        return { status: "unavailable" };
      default:
        return { status: "failed" };
    }
  },
};
