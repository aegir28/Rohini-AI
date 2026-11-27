import { z } from "zod";
import type { NoticeList, ShareRevoked, VisitBooking, VisitBookingInput, VisitShare, VisitSlot } from "@/domain/visit-patient";

/**
 * Wire <-> domain for the patient side of Visit Flow v2. Strict snake_case; optional means ABSENT, never null (the server
 * omits an empty optional field, and an explicit null in a request is a 422). Keys mirror backend/app/schemas/visit.py;
 * a parity test reads that file.
 */
const STATUS = z.enum([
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

export const SlotListWireSchema = z.strictObject({
  timezone: z.literal("Asia/Kolkata"),
  slots: z.array(z.strictObject({ start: z.string().min(1), end: z.string().min(1) })),
});
export function decodeSlots(wire: unknown): VisitSlot[] {
  return SlotListWireSchema.parse(wire).slots;
}

export const BookingItemWireSchema = z.strictObject({
  id: z.string().min(1),
  clinic_label: z.string().min(1),
  clinic_phone: z.string().optional(),
  slot_start: z.string().min(1),
  slot_end: z.string().min(1),
  requested_start: z.string().optional(),
  status: STATUS,
  reply: z.string().optional(),
  expires_at: z.string().min(1),
  share_brief: z.boolean(),
  share_contact: z.boolean(),
  share_expires_at: z.string().optional(),
  share_active: z.boolean(),
  link_id: z.string().optional(),
  created_at: z.string().min(1),
  clinic_code: z.string().optional(),
  clinic_address: z.string().optional(),
});
export const BookingListWireSchema = z.strictObject({ items: z.array(BookingItemWireSchema) });

export function decodeBookings(wire: unknown): VisitBooking[] {
  return BookingListWireSchema.parse(wire).items.map((i) => ({
    id: i.id,
    clinicLabel: i.clinic_label,
    clinicPhone: i.clinic_phone,
    slotStart: i.slot_start,
    slotEnd: i.slot_end,
    requestedStart: i.requested_start,
    status: i.status,
    reply: i.reply,
    expiresAt: i.expires_at,
    shareBrief: i.share_brief,
    shareContact: i.share_contact,
    shareExpiresAt: i.share_expires_at,
    shareActive: i.share_active,
    linkId: i.link_id,
    createdAt: i.created_at,
    clinicCode: i.clinic_code,
    clinicAddress: i.clinic_address,
  }));
}

export const BookingCreatedWireSchema = z.strictObject({ id: z.string().min(1) });

export const ShareItemWireSchema = z.strictObject({
  link_id: z.string().min(1),
  clinic_label: z.string().min(1),
  booking_id: z.string().optional(),
  booking_status: STATUS.optional(),
  created_at: z.string().min(1),
  expires_at: z.string().min(1),
  revoked_at: z.string().optional(),
  active: z.boolean(),
  view_count: z.number().int().min(0),
  last_viewed_at: z.string().optional(),
});
export const ShareListWireSchema = z.strictObject({ items: z.array(ShareItemWireSchema) });

export function decodeShares(wire: unknown): VisitShare[] {
  return ShareListWireSchema.parse(wire).items.map((i) => ({
    linkId: i.link_id,
    clinicLabel: i.clinic_label,
    bookingId: i.booking_id,
    bookingStatus: i.booking_status,
    createdAt: i.created_at,
    expiresAt: i.expires_at,
    revokedAt: i.revoked_at,
    active: i.active,
    viewCount: i.view_count,
    lastViewedAt: i.last_viewed_at,
  }));
}

export const ShareRevokedWireSchema = z.strictObject({
  revoked: z.literal(true),
  booking_cancelled: z.boolean(),
  booking_id: z.string().optional(),
});
export function decodeShareRevoked(wire: unknown): ShareRevoked {
  const w = ShareRevokedWireSchema.parse(wire);
  return { bookingCancelled: w.booking_cancelled, bookingId: w.booking_id };
}

export const NoticeItemWireSchema = z.strictObject({
  id: z.string().min(1),
  audience: z.enum(["patient", "clinic"]),
  partner_id: z.string().optional(),
  type: z.enum([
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
  ]),
  title: z.string(),
  body: z.string(),
  deep_link: z.string(),
  created_at: z.string().min(1),
  read: z.boolean(),
  params: z.strictObject({ clinic: z.string().optional(), at: z.string().optional() }).optional(),
});
export const NoticeListWireSchema = z.strictObject({ items: z.array(NoticeItemWireSchema), unread: z.number().int().min(0) });

export function decodeNotices(wire: unknown): NoticeList {
  const w = NoticeListWireSchema.parse(wire);
  return {
    unread: w.unread,
    items: w.items.map((n) => ({
      id: n.id,
      audience: n.audience,
      partnerId: n.partner_id,
      type: n.type,
      title: n.title,
      body: n.body,
      deepLink: n.deep_link,
      createdAt: n.created_at,
      read: n.read,
      params: n.params,
    })),
  };
}

export const CountWireSchema = z.strictObject({ count: z.number().int().min(0) });

/** The request body. An optional field is sent only when there is a value (never null). */
export function encodeBookingInput(input: VisitBookingInput): Record<string, unknown> {
  const patient: Record<string, unknown> = {
    name: input.patient.name,
    age: input.patient.age,
    sex: input.patient.sex,
    booked_for: input.patient.bookedFor,
  };
  if (input.patient.contact) patient.contact = input.patient.contact;
  const body: Record<string, unknown> = {
    code: input.code,
    slot_start: input.slotStart,
    consent: true,
    consent_version: input.consentVersion,
    share: { brief: input.share.brief, contact: input.share.contact, days: input.share.days },
    patient,
  };
  if (input.caseId && input.runId) {
    body.case_id = input.caseId;
    body.run_id = input.runId;
  }
  return body;
}
