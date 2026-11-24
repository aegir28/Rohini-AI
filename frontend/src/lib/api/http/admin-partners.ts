import { z } from "zod";
import type { AdminApplication, AdminPartner } from "@/domain/admin-partners";

/** Wire <-> domain for the owner's clinic screens. Strict snake_case on the wire; optional means ABSENT, never null. */
export const AdminApplicationListWireSchema = z.strictObject({
  applications: z.array(
    z.strictObject({
      id: z.string().min(1),
      label: z.string().min(1),
      kind: z.enum(["hospital", "clinic", "lab", "doctor"]),
      city: z.string().min(1),
      phone: z.string().min(1),
      registration_no: z.string().optional(),
      status: z.enum(["pending", "approved", "rejected"]),
      applicant_email: z.string().optional(),
      created_at: z.string().min(1),
    }),
  ),
});

export function decodeAdminApplications(wire: unknown): AdminApplication[] {
  return AdminApplicationListWireSchema.parse(wire).applications.map((a) => ({
    id: a.id,
    label: a.label,
    kind: a.kind,
    city: a.city,
    phone: a.phone,
    registrationNo: a.registration_no,
    status: a.status,
    applicantEmail: a.applicant_email,
    createdAt: a.created_at,
  }));
}

export const AdminDecidedWireSchema = z.strictObject({ partner_id: z.string().optional() });

export const AdminPartnerListWireSchema = z.strictObject({
  partners: z.array(
    z.strictObject({
      id: z.string().min(1),
      code: z.string().min(1),
      label: z.string().min(1),
      bonus_credits: z.number().int().min(0),
      active: z.boolean(),
      created_at: z.string().min(1),
      redemptions: z.number().int().min(0),
      subscription_tier: z.enum(["solo_doctor", "clinic", "hospital"]).optional(),
      subscription_status: z.enum(["trial", "active", "past_due", "cancelled"]),
      monthly_price_inr: z.number().int().min(0).optional(),
      trial_ends_at: z.string().optional(),
      featured: z.boolean(),
      hidden: z.boolean(),
      phone_verified: z.boolean(),
      recent_reports: z.number().int().min(0),
    }),
  ),
});

export function decodeAdminPartners(wire: unknown): AdminPartner[] {
  return AdminPartnerListWireSchema.parse(wire).partners.map((p) => ({
    id: p.id,
    code: p.code,
    label: p.label,
    active: p.active,
    subscriptionTier: p.subscription_tier,
    subscriptionStatus: p.subscription_status,
    monthlyPriceInr: p.monthly_price_inr,
    trialEndsAt: p.trial_ends_at,
    featured: p.featured,
    hidden: p.hidden,
    phoneVerified: p.phone_verified,
    recentReports: p.recent_reports,
  }));
}
