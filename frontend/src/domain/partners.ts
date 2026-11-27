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

/** A tied-up hospital, clinic, lab or doctor shown to a patient near their location. */
export const PartnerKindSchema = z.enum(["hospital", "clinic", "lab", "doctor"]);
export type PartnerKind = z.infer<typeof PartnerKindSchema>;

export const ReportReasonSchema = z.enum(["no_answer", "wrong_info", "closed", "other"]);
export type ReportReason = z.infer<typeof ReportReasonSchema>;

export const LeadActionSchema = z.enum(["viewed", "called", "directions", "booked"]);
export type LeadAction = z.infer<typeof LeadActionSchema>;

export const NearbyPartnerSchema = z.object({
  id: z.string().min(1),
  code: z.string().min(1),
  label: z.string().min(1),
  kind: PartnerKindSchema,
  city: z.string().optional(),
  specialty: z.string().optional(),
  phone: z.string().optional(),
  bookingUrl: z.string().optional(),
  /** From the clinic's own profile; absent until the clinic fills it in. */
  address: z.string().optional(),
  featured: z.boolean(),
  distanceKm: z.number().min(0),
});
export type NearbyPartner = z.infer<typeof NearbyPartnerSchema>;
