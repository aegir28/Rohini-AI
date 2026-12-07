/**
 * Buying report packs. The server is the only one that adds reports: it verifies every Google Play purchase token
 * (Android app) or Razorpay payment proof (website) before crediting the account. Nothing here trusts the client.
 */
import { openCheckout } from "@/features/credits/checkout";
import { playBilling } from "@/features/credits/google-play-bridge";
import { z } from "zod";
import { call } from "./http";

const PlayConfirmedWire = z.object({ status: z.enum(["credited", "already_credited", "pending", "cancelled"]), consumed: z.boolean() });
const OrderWire = z.object({ order_id: z.string().min(1), key_id: z.string().min(1), amount_minor: z.int().min(1), currency: z.enum(["INR", "USD"]), quantity: z.int().min(1) });
const PaidWire = z.object({ balance: z.int(), added: z.int() });

export type BuyResult = "paid" | "pending" | "closed" | "failed" | "unavailable";

export interface PlayInfo {
  accountId: string;
  products: { packId: string; productId: string }[];
}

export const isAndroidApp = (): boolean => process.env.NEXT_PUBLIC_TARGET === "app";

async function confirmPlay(productId: string, token: string): Promise<BuyResult> {
  try {
    const done = PlayConfirmedWire.parse(await call("POST", "/credits/play/confirm", { body: { product_id: productId, purchase_token: token } }));
    if (done.status === "pending") return "pending";
    if (done.status === "cancelled") return "closed";
    if (!done.consumed) await playBilling.consume(token);
    return "paid";
  } catch (e) {
    return (e as { code?: string }).code === "PAYMENT_INVALID" ? "failed" : "pending";
  }
}

/** Purchases Google Play still holds unconfirmed (app closed mid-payment, network drop): confirm them now. */
export async function restorePlay(): Promise<number> {
  if (!isAndroidApp() || !playBilling.available()) return 0;
  let paid = 0;
  for (const p of await playBilling.unconsumed()) if ((await confirmPlay(p.productId, p.token)) === "paid") paid += 1;
  return paid;
}

export async function buyPack(packId: string, play: PlayInfo | null, email: string | null): Promise<BuyResult> {
  if (isAndroidApp()) {
    const product = play?.products.find((p) => p.packId === packId);
    if (!play || !product || !playBilling.available()) return "unavailable";
    const outcome = await playBilling.buy(product.productId, play.accountId);
    switch (outcome.status) {
      case "purchased":
        return confirmPlay(outcome.productId, outcome.token);
      case "cancelled":
        return "closed";
      case "pending":
        return "pending";
      case "already_owned":
        return (await restorePlay()) > 0 ? "paid" : "pending";
      case "unavailable":
        return "unavailable";
      default:
        return "failed";
    }
  }
  try {
    const w = OrderWire.parse(await call("POST", "/credits/orders", { body: { pack_id: packId, currency: "INR" } }));
    const order = { orderId: w.order_id, keyId: w.key_id, amountMinor: w.amount_minor, currency: w.currency, quantity: w.quantity };
    const outcome = await openCheckout(order, { email: email ?? undefined });
    if (outcome.status !== "paid") return outcome.status;
    try {
      const p = outcome.proof;
      PaidWire.parse(await call("POST", "/credits/confirm", { body: { razorpay_order_id: p.razorpayOrderId, razorpay_payment_id: p.razorpayPaymentId, razorpay_signature: p.razorpaySignature } }));
      return "paid";
    } catch {
      return "pending";
    }
  } catch (e) {
    return (e as { status?: number }).status === 503 ? "unavailable" : "failed";
  }
}
