import { z } from "zod";

/**
 * Patient side of Visit Flow v2 (company/engineering/visit-flow-api.md). A booking is a REQUEST the clinic decides.
 * Times are real instants (ISO 8601 with an offset); show them in Asia/Kolkata. Optional means absent, never null.
 */
export const VisitStatusSchema = z.enum([
  "requested",
  "confirmed",
  "declined",
  "proposed_other_time",
  "cancelled_by_patient",
  "cancelled_by_clinic",
  "expired",
  "completed",
  "no_show",
]);
export type VisitStatus = z.infer<typeof VisitStatusSchema>;

export const VisitSlotSchema = z.object({ start: z.string().min(1), end: z.string().min(1) });
export type VisitSlot = z.infer<typeof VisitSlotSchema>;

export const VisitBookingSchema = z.object({
  id: z.string().min(1),
  clinicLabel: z.string().min(1),
  /** Only once the booking is confirmed or completed. */
  clinicPhone: z.string().optional(),
  slotStart: z.string().min(1),
  slotEnd: z.string().min(1),
  /** After the clinic proposed another time: the time the patient first asked for. */
  requestedStart: z.string().optional(),
  status: VisitStatusSchema,
  /** The clinic's own words (at most 200 characters). */
  reply: z.string().optional(),
  expiresAt: z.string().min(1),
  shareBrief: z.boolean(),
  shareContact: z.boolean(),
  shareExpiresAt: z.string().optional(),
  shareActive: z.boolean(),
  linkId: z.string().optional(),
  createdAt: z.string().min(1),
  /** The clinic's code, so "change time" opens the slot picker on the same clinic. */
  clinicCode: z.string().optional(),
  /** From the clinic's own profile, once the booking is confirmed. Directions use it. */
  clinicAddress: z.string().optional(),
});
export type VisitBooking = z.infer<typeof VisitBookingSchema>;

export const VisitShareSchema = z.object({
  linkId: z.string().min(1),
  clinicLabel: z.string().min(1),
  bookingId: z.string().optional(),
  bookingStatus: VisitStatusSchema.optional(),
  createdAt: z.string().min(1),
  expiresAt: z.string().min(1),
  revokedAt: z.string().optional(),
  active: z.boolean(),
  viewCount: z.number().int().min(0),
  lastViewedAt: z.string().optional(),
});
export type VisitShare = z.infer<typeof VisitShareSchema>;

export const ShareRevokedSchema = z.object({ bookingCancelled: z.boolean(), bookingId: z.string().optional() });
export type ShareRevoked = z.infer<typeof ShareRevokedSchema>;

export const NoticeTypeSchema = z.enum([
  "new_request",
  "confirmed",
  "declined",
  "proposed_other_time",
  "proposal_accepted",
  "proposal_declined",
  "cancelled_by_patient",
  "cancelled_by_clinic",
  "expired",
  "share_revoked",
  "rescheduled",
]);
export type NoticeType = z.infer<typeof NoticeTypeSchema>;

export const VisitNoticeSchema = z.object({
  id: z.string().min(1),
  audience: z.enum(["patient", "clinic"]),
  partnerId: z.string().optional(),
  type: NoticeTypeSchema,
  /** Server text in English. The screen localises by `type`; it never shows a patient name or a health detail. */
  title: z.string(),
  body: z.string(),
  deepLink: z.string(),
  createdAt: z.string().min(1),
  read: z.boolean(),
  /** The clinic's name and the time (an instant): the screen writes the sentence in the person's language from these. */
  params: z.object({ clinic: z.string().optional(), at: z.string().optional() }).optional(),
});
export type VisitNotice = z.infer<typeof VisitNoticeSchema>;

export const NoticeListSchema = z.object({ items: z.array(VisitNoticeSchema), unread: z.number().int().min(0) });
export type NoticeList = z.infer<typeof NoticeListSchema>;

export const VisitSlotListSchema = z.array(VisitSlotSchema);

/** What the patient sends. `share.days` 1 to 60 (default 30). Name, age and sex travel with every request. */
export type VisitBookingInput = {
  code: string;
  slotStart: string;
  consentVersion: string;
  share: { brief: boolean; contact: boolean; days: number };
  patient: { name: string; age: number; sex: "female" | "male" | "other"; bookedFor: "self" | "someone_else"; contact?: string };
  caseId?: string;
  runId?: string;
};

/** Statuses in which the clinic still holds a slot for the patient (the booking is alive). */
export const ALIVE: ReadonlySet<VisitStatus> = new Set(["requested", "proposed_other_time", "confirmed"]);
export const ENDED_WITHOUT_VISIT: ReadonlySet<VisitStatus> = new Set(["declined", "cancelled_by_patient", "cancelled_by_clinic", "expired"]);
