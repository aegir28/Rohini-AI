import { z } from "zod";

/** A partner/referral code: what a hospital or clinic hands a patient, redeemed once per account. */
export const PartnerOfferSchema = z.object({
  label: z.string().min(1),
  bonusCredits: z.number().int().min(0),
});
export type PartnerOffer = z.infer<typeof PartnerOfferSchema>;

export const CodeCheckedSchema = z.object({
  offer: PartnerOfferSchema.optional(),
});
export type CodeChecked = z.infer<typeof CodeCheckedSchema>;

export const CodeRedeemedSchema = z.object({
  label: z.string().min(1),
  bonusCredits: z.number().int().min(0),
  balance: z.number().int().min(0),
});
export type CodeRedeemed = z.infer<typeof CodeRedeemedSchema>;
