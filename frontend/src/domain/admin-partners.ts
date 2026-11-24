import { z } from "zod";
import { PartnerKindSchema } from "./partners";

/** The owner's view of clinics: applications waiting for a decision, and every partner with what needs a look. */
export const AdminApplicationSchema = z.object({
  id: z.string().min(1),
  label: z.string().min(1),
  kind: PartnerKindSchema,
  city: z.string().min(1),
  phone: z.string().min(1),
  registrationNo: z.string().optional(),
  status: z.enum(["pending", "approved", "rejected"]),
  applicantEmail: z.string().optional(),
  createdAt: z.string().min(1),
});
export type AdminApplication = z.infer<typeof AdminApplicationSchema>;

export const AdminPartnerSchema = z.object({
  id: z.string().min(1),
  code: z.string().min(1),
  label: z.string().min(1),
  active: z.boolean(),
  subscriptionTier: z.enum(["solo_doctor", "clinic", "hospital"]).optional(),
  subscriptionStatus: z.enum(["trial", "active", "past_due", "cancelled"]),
  monthlyPriceInr: z.number().int().min(0).optional(),
  trialEndsAt: z.string().optional(),
  featured: z.boolean(),
  hidden: z.boolean(),
  phoneVerified: z.boolean(),
  recentReports: z.number().int().min(0),
});
export type AdminPartner = z.infer<typeof AdminPartnerSchema>;

export interface DecideApplicationInput {
  approve: boolean;
  code?: string;
  lat?: number;
  lng?: number;
  phoneVerified?: boolean;
}
