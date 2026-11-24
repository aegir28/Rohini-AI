import { z } from "zod";
import type { ClinicBilling, ClinicLookup, ClinicStats, ClinicSummary, InboxItem } from "@/domain/clinic";

/** Wire <-> domain for a clinic's workspace. Strict snake_case on the wire; optional means ABSENT, never null. */
const KIND = z.enum(["hospital", "clinic", "lab", "doctor"]);

export const ClinicSummaryWireSchema = z.strictObject({
  id: z.string().min(1),
  code: z.string().min(1),
  label: z.string().min(1),
  kind: KIND,
  subscription_tier: z.enum(["solo_doctor", "clinic", "hospital"]).optional(),
  subscription_status: z.enum(["trial", "active", "past_due", "cancelled"]),
  monthly_price_inr: z.number().int().min(0).optional(),
  trial_ends_at: z.string().optional(),
  trial_days_left: z.number().int().min(0).optional(),
  accepting: z.boolean(),
});

export const ClinicListWireSchema = z.strictObject({ clinics: z.array(ClinicSummaryWireSchema) });

export function decodeClinicList(wire: unknown): ClinicSummary[] {
  return ClinicListWireSchema.parse(wire).clinics.map((c) => ({
    id: c.id,
    code: c.code,
    label: c.label,
    kind: c.kind,
    subscriptionTier: c.subscription_tier,
    subscriptionStatus: c.subscription_status,
    monthlyPriceInr: c.monthly_price_inr,
    trialEndsAt: c.trial_ends_at,
    trialDaysLeft: c.trial_days_left,
    accepting: c.accepting,
  }));
}

export const ClinicLookupWireSchema = z.strictObject({ label: z.string().min(1), kind: KIND, city: z.string().optional() });

export function decodeClinicLookup(wire: unknown): ClinicLookup {
  return ClinicLookupWireSchema.parse(wire);
}

export const ClinicStatsWireSchema = z.strictObject({
  received: z.number().int().min(0),
  opened: z.number().int().min(0),
  estimated_minutes_saved: z.number().int().min(0),
  nearby_viewed: z.number().int().min(0),
  nearby_called: z.number().int().min(0),
  nearby_directions: z.number().int().min(0),
  nearby_booked: z.number().int().min(0),
});

export function decodeClinicStats(wire: unknown): ClinicStats {
  const w = ClinicStatsWireSchema.parse(wire);
  return {
    received: w.received,
    opened: w.opened,
    estimatedMinutesSaved: w.estimated_minutes_saved,
    nearbyViewed: w.nearby_viewed,
    nearbyCalled: w.nearby_called,
    nearbyDirections: w.nearby_directions,
    nearbyBooked: w.nearby_booked,
  };
}

export const InboxWireSchema = z.strictObject({
  items: z.array(
    z.strictObject({
      id: z.string().min(1),
      received_at: z.string().min(1),
      opened: z.boolean(),
      last_opened_at: z.string().optional(),
      patient_label: z.string().optional(),
    }),
  ),
});

export function decodeInbox(wire: unknown): InboxItem[] {
  return InboxWireSchema.parse(wire).items.map((i) => ({
    id: i.id,
    receivedAt: i.received_at,
    opened: i.opened,
    lastOpenedAt: i.last_opened_at,
    patientLabel: i.patient_label,
  }));
}

export const ClinicBillingWireSchema = z.strictObject({
  subscription_status: z.enum(["trial", "active", "past_due", "cancelled"]),
  trial_ends_at: z.string().optional(),
  paid_through: z.string().optional(),
  grace_ends_at: z.string().optional(),
  grace_days: z.number().int().min(0),
  play_product_id: z.string().optional(),
  play_account_id: z.string().optional(),
  manage_url: z.string().optional(),
  invoices: z.array(
    z.strictObject({
      id: z.string().min(1),
      invoice_number: z.string().min(1),
      period_months: z.number().int().min(1),
      base_amount_paise: z.number().int().min(0),
      gst_rate_bp: z.number().int().min(0),
      gst_amount_paise: z.number().int().min(0),
      total_paise: z.number().int().min(0),
      status: z.enum(["issued", "paid", "void", "partially_refunded", "refunded"]),
      created_at: z.string().min(1),
      paid_at: z.string().optional(),
    }),
  ),
});

export function decodeClinicBilling(wire: unknown): ClinicBilling {
  const w = ClinicBillingWireSchema.parse(wire);
  return {
    subscriptionStatus: w.subscription_status,
    trialEndsAt: w.trial_ends_at,
    paidThrough: w.paid_through,
    graceEndsAt: w.grace_ends_at,
    graceDays: w.grace_days,
    playProductId: w.play_product_id,
    playAccountId: w.play_account_id,
    manageUrl: w.manage_url,
    invoices: w.invoices.map((i) => ({
      id: i.id,
      invoiceNumber: i.invoice_number,
      periodMonths: i.period_months,
      totalPaise: i.total_paise,
      status: i.status,
      createdAt: i.created_at,
      paidAt: i.paid_at,
    })),
  };
}

export const PlayConfirmedWireSchema = z.strictObject({
  subscription_status: z.enum(["trial", "active", "past_due", "cancelled"]),
});
