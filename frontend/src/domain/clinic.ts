import { z } from "zod";
import { PartnerKindSchema } from "./partners";

/**
 * A clinic's own workspace: the account is a member of the clinic (added by an administrator), patients send it
 * cases, and it sees its own numbers. `estimatedMinutesSaved` is an ESTIMATE (about two minutes of history-taking per
 * case a doctor opened), never a measurement, and every screen that shows it says so.
 */
export const SubscriptionStatusSchema = z.enum(["trial", "active", "cancelled"]);
export type SubscriptionStatus = z.infer<typeof SubscriptionStatusSchema>;

export const ClinicSummarySchema = z.object({
  id: z.string().min(1),
  code: z.string().min(1),
  label: z.string().min(1),
  kind: PartnerKindSchema,
  subscriptionTier: z.enum(["solo_doctor", "clinic", "hospital"]).optional(),
  subscriptionStatus: SubscriptionStatusSchema,
  monthlyPriceInr: z.number().int().min(0).optional(),
  trialEndsAt: z.string().optional(),
  /** Whole days left on the one-time free trial; present only while the trial is running. */
  trialDaysLeft: z.number().int().min(0).optional(),
  /** Whether patients can send cases right now (switched on, and paid up or inside the trial). */
  accepting: z.boolean(),
});
export type ClinicSummary = z.infer<typeof ClinicSummarySchema>;

export const ClinicLookupSchema = z.object({
  label: z.string().min(1),
  kind: PartnerKindSchema,
  city: z.string().optional(),
});
export type ClinicLookup = z.infer<typeof ClinicLookupSchema>;

export const ClinicStatsSchema = z.object({
  received: z.number().int().min(0),
  opened: z.number().int().min(0),
  estimatedMinutesSaved: z.number().int().min(0),
  nearbyViewed: z.number().int().min(0),
  nearbyCalled: z.number().int().min(0),
  nearbyDirections: z.number().int().min(0),
  nearbyBooked: z.number().int().min(0),
});
export type ClinicStats = z.infer<typeof ClinicStatsSchema>;

export const InboxItemSchema = z.object({
  id: z.string().min(1),
  receivedAt: z.string().min(1),
  opened: z.boolean(),
  lastOpenedAt: z.string().optional(),
  /** What the patient typed when they sent it, if anything; never read from their account. */
  patientLabel: z.string().optional(),
});
export type InboxItem = z.infer<typeof InboxItemSchema>;
