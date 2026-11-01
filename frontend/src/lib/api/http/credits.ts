import { z } from "zod";
import { CreditOrderSchema, CreditPaidSchema, CreditsSummarySchema } from "@/domain/schemas";
import type { CreditOrder, CreditPaid, CreditPaymentProof, CreditsSummary } from "@/domain/types";

/** Wire <-> domain for /credits. The wire is snake_case and STRICT; optional means ABSENT, never null. */
const Reason = z.enum(["signup", "purchase", "analysis", "refund", "admin_grant", "admin_adjust"]);

const PackWire = z.strictObject({
  id: z.string(),
  credits: z.number().int(),
  label: z.string(),
  prices: z.strictObject({ INR: z.number().int(), USD: z.number().int() }),
});

const SummaryWire = z.strictObject({
  balance: z.number().int(),
  can_buy: z.boolean(),
  packs: z.array(PackWire).default([]),
  recent: z.array(z.strictObject({ delta: z.number().int(), reason: Reason, created_at: z.string() })),
});

const OrderWire = z.strictObject({
  order_id: z.string(),
  key_id: z.string(),
  amount_minor: z.number().int(),
  currency: z.enum(["INR", "USD"]),
  quantity: z.number().int(),
});

const PaidWire = z.strictObject({ balance: z.number().int(), added: z.number().int() });

export function decodeCredits(wire: unknown): CreditsSummary {
  const w = SummaryWire.parse(wire);
  return CreditsSummarySchema.parse({
    balance: w.balance,
    canBuy: w.can_buy,
    packs: w.packs.map((p) => ({ id: p.id, credits: p.credits, label: p.label, prices: p.prices })),
    recent: w.recent.map((r) => ({ delta: r.delta, reason: r.reason, createdAt: r.created_at })),
  });
}

export function decodeCreditOrder(wire: unknown): CreditOrder {
  const w = OrderWire.parse(wire);
  return CreditOrderSchema.parse({ orderId: w.order_id, keyId: w.key_id, amountMinor: w.amount_minor, currency: w.currency, quantity: w.quantity });
}

export function decodeCreditPaid(wire: unknown): CreditPaid {
  return CreditPaidSchema.parse(PaidWire.parse(wire));
}

export function encodePaymentProof(proof: CreditPaymentProof): Record<string, string> {
  return {
    razorpay_order_id: proof.razorpayOrderId,
    razorpay_payment_id: proof.razorpayPaymentId,
    razorpay_signature: proof.razorpaySignature,
  };
}
