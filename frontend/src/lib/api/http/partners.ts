import { z } from "zod";
import type { CodeChecked, CodeRedeemed } from "@/domain/partners";

/**
 * Wire <-> domain for partner/referral codes. The wire is snake_case and strict, like every other resource.
 * Optional means ABSENT, never null.
 */
export const PartnerOfferWireSchema = z.strictObject({
  label: z.string().min(1),
  bonus_credits: z.number().int().min(0),
});

export const CodeCheckedWireSchema = z.strictObject({
  offer: PartnerOfferWireSchema.optional(),
});

export const CodeRedeemedWireSchema = z.strictObject({
  label: z.string().min(1),
  bonus_credits: z.number().int().min(0),
  balance: z.number().int().min(0),
});

export function decodeCodeChecked(wire: unknown): CodeChecked {
  const w = CodeCheckedWireSchema.parse(wire);
  return w.offer ? { offer: { label: w.offer.label, bonusCredits: w.offer.bonus_credits } } : {};
}

export function decodeCodeRedeemed(wire: unknown): CodeRedeemed {
  const w = CodeRedeemedWireSchema.parse(wire);
  return { label: w.label, bonusCredits: w.bonus_credits, balance: w.balance };
}
