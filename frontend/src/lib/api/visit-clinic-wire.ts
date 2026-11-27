import { z } from "zod";
import type { CaseReport } from "@/domain/case-report";
import type {
  AvailabilityWindow,
  BookingHealthRow,
  BookingSettings,
  ClinicBooking,
  ClinicBrief,
  ClinicInvite,
  ClinicMember,
  ClinicNotice,
  ClinicSlot,
  NoticeFeed,
  VisitBlock,
} from "@/domain/visit-clinic";

/**
 * Wire <-> domain for the clinic side of Visit Flow v2 (company/engineering/visit-flow-api.md, sections 6 to 10).
 * Strict snake_case on the wire; an optional field is ABSENT, never null. A response with a field we do not know
 * fails loudly instead of being half-read.
 */
const Id = z.string().min(1);
const Instant = z.string().min(10);
export const STATUS = z.enum(["requested", "confirmed", "declined", "proposed_other_time", "cancelled_by_patient", "cancelled_by_clinic", "expired", "completed", "no_show"]);
export const ROLE = z.enum(["owner", "doctor", "staff"]);
const NOTICE_TYPE = z.enum(["new_request", "confirmed", "declined", "proposed_other_time", "proposal_accepted", "proposal_declined", "cancelled_by_patient", "cancelled_by_clinic", "expired", "share_revoked"]);

export const ClinicBookingWireSchema = z.strictObject({
  id: Id,
  status: STATUS,
  slot_start: Instant,
  slot_end: Instant,
  requested_start: Instant.optional(),
  is_new_patient: z.boolean(),
  reply: z.string().optional(),
  expires_at: Instant,
  answered_at: Instant.optional(),
  created_at: Instant,
  link_id: Id.optional(),
  patient_name: z.string().optional(),
  patient_age: z.number().int().min(0).max(120).optional(),
  patient_sex: z.enum(["female", "male", "other"]).optional(),
  booked_for: z.enum(["self", "someone_else"]).optional(),
  patient_contact: z.string().optional(),
  consent_version: z.string().optional(),
  share_brief: z.boolean(),
  share_contact: z.boolean(),
  share_expires_at: Instant.optional(),
  patient_blocked: z.boolean(),
});
export const ClinicBookingListWireSchema = z.strictObject({ items: z.array(ClinicBookingWireSchema) });

export function decodeBookings(wire: unknown): ClinicBooking[] {
  return ClinicBookingListWireSchema.parse(wire).items.map((b) => ({
    id: b.id,
    status: b.status,
    slotStart: b.slot_start,
    slotEnd: b.slot_end,
    requestedStart: b.requested_start,
    isNewPatient: b.is_new_patient,
    reply: b.reply,
    expiresAt: b.expires_at,
    answeredAt: b.answered_at,
    createdAt: b.created_at,
    linkId: b.link_id,
    patientName: b.patient_name,
    patientAge: b.patient_age,
    patientSex: b.patient_sex,
    bookedFor: b.booked_for,
    patientContact: b.patient_contact,
    consentVersion: b.consent_version,
    shareBrief: b.share_brief,
    shareContact: b.share_contact,
    shareExpiresAt: b.share_expires_at,
    patientBlocked: b.patient_blocked,
  }));
}

export const BlockListWireSchema = z.strictObject({
  items: z.array(z.strictObject({ id: Id, booking_id: Id.optional(), patient_name: z.string().optional(), blocked_at: Instant })),
});
export function decodeBlocks(wire: unknown): VisitBlock[] {
  return BlockListWireSchema.parse(wire).items.map((b) => ({ id: b.id, bookingId: b.booking_id, patientName: b.patient_name, blockedAt: b.blocked_at }));
}

export const SettingsWireSchema = z.strictObject({
  slot_minutes: z.union([z.literal(10), z.literal(15), z.literal(20), z.literal(30), z.literal(45), z.literal(60)]),
  capacity: z.number().int().min(1).max(20),
  horizon_days: z.number().int().min(1).max(60),
  min_notice_minutes: z.number().int().min(0).max(10080),
  expiry_hours: z.number().int().min(1).max(168),
  timezone: z.literal("Asia/Kolkata"),
});
export function decodeSettings(wire: unknown): BookingSettings {
  const w = SettingsWireSchema.parse(wire);
  return { slotMinutes: w.slot_minutes, capacity: w.capacity, horizonDays: w.horizon_days, minNoticeMinutes: w.min_notice_minutes, expiryHours: w.expiry_hours, timezone: w.timezone };
}
export function encodeSettings(s: BookingSettings) {
  return { slot_minutes: s.slotMinutes, capacity: s.capacity, horizon_days: s.horizonDays, min_notice_minutes: s.minNoticeMinutes, expiry_hours: s.expiryHours, timezone: s.timezone };
}

const HHMM = z.string().regex(/^([01][0-9]|2[0-3]):[0-5][0-9]$/);
export const AvailabilityWireSchema = z.strictObject({
  windows: z.array(z.strictObject({ weekday: z.number().int().min(0).max(6), start: HHMM, end: HHMM })).max(28),
});
export function decodeAvailability(wire: unknown): AvailabilityWindow[] {
  return AvailabilityWireSchema.parse(wire).windows;
}
export const encodeAvailability = (windows: AvailabilityWindow[]) => ({ windows: windows.map((w) => ({ weekday: w.weekday, start: w.start, end: w.end })) });

export const ClosuresWireSchema = z.strictObject({ days: z.array(z.string().regex(/^\d{4}-\d{2}-\d{2}$/)) });
export const ClosureSetWireSchema = z.strictObject({ affected_bookings: z.number().int().min(0) });

export const ClinicSlotsWireSchema = z.strictObject({
  slots: z.array(z.strictObject({ start: Instant, end: Instant, held: z.number().int().min(0), capacity: z.number().int().min(1) })),
});
export function decodeClinicSlots(wire: unknown): ClinicSlot[] {
  return ClinicSlotsWireSchema.parse(wire).slots;
}

export const MembersWireSchema = z.strictObject({
  members: z.array(z.strictObject({ user_id: Id, email: z.string(), role: ROLE, is_me: z.boolean() })),
});
export function decodeMembers(wire: unknown): ClinicMember[] {
  return MembersWireSchema.parse(wire).members.map((m) => ({ userId: m.user_id, email: m.email, role: m.role, isMe: m.is_me }));
}
export const InvitesWireSchema = z.strictObject({
  invites: z.array(z.strictObject({ id: Id, email: z.string(), role: ROLE, created_at: Instant, expires_at: Instant })),
});
export function decodeInvites(wire: unknown): ClinicInvite[] {
  return InvitesWireSchema.parse(wire).invites.map((i) => ({ id: i.id, email: i.email, role: i.role, createdAt: i.created_at, expiresAt: i.expires_at }));
}
export const InviteCreatedWireSchema = z.strictObject({ id: Id });
export const RolesWireSchema = z.strictObject({ roles: z.array(z.strictObject({ partner_id: Id, role: ROLE })) });
export function decodeRoles(wire: unknown) {
  return RolesWireSchema.parse(wire).roles.map((r) => ({ partnerId: r.partner_id, role: r.role }));
}

export const NoticesWireSchema = z.strictObject({
  items: z.array(
    z.strictObject({
      id: Id,
      audience: z.enum(["patient", "clinic"]),
      partner_id: Id.optional(),
      type: NOTICE_TYPE,
      title: z.string(),
      body: z.string(),
      deep_link: z.string(),
      created_at: Instant,
      read: z.boolean(),
    }),
  ),
  unread: z.number().int().min(0),
});
export function decodeNotices(wire: unknown): NoticeFeed {
  const w = NoticesWireSchema.parse(wire);
  const items: ClinicNotice[] = w.items.map((n) => ({ id: n.id, partnerId: n.partner_id, type: n.type, title: n.title, body: n.body, deepLink: n.deep_link, createdAt: n.created_at, read: n.read }));
  return { items, unread: w.unread };
}
export const CountWireSchema = z.strictObject({ count: z.number().int().min(0) });

export const BookingHealthWireSchema = z.strictObject({
  days: z.number().int().min(1).max(365),
  clinics: z.array(
    z.strictObject({
      partner_id: Id,
      clinic_label: z.string(),
      requests: z.number().int().min(0),
      answered_within_24h: z.number().int().min(0),
      unanswered: z.number().int().min(0),
      confirmed: z.number().int().min(0),
      declined: z.number().int().min(0),
      cancelled: z.number().int().min(0),
      expired: z.number().int().min(0),
      completed: z.number().int().min(0),
      no_show: z.number().int().min(0),
    }),
  ),
});
export function decodeBookingHealth(wire: unknown): { days: number; clinics: BookingHealthRow[] } {
  const w = BookingHealthWireSchema.parse(wire);
  return {
    days: w.days,
    clinics: w.clinics.map((c) => ({
      partnerId: c.partner_id,
      clinicLabel: c.clinic_label,
      requests: c.requests,
      answeredWithin24h: c.answered_within_24h,
      unanswered: c.unanswered,
      confirmed: c.confirmed,
      declined: c.declined,
      cancelled: c.cancelled,
      expired: c.expired,
      completed: c.completed,
      noShow: c.no_show,
    })),
  };
}

const clean = (s: string, max = 160) => s.replace(/\s+/g, " ").trim().slice(0, max);
const unique = (items: string[], limit: number) => {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const raw of items) {
    const item = clean(raw);
    if (item && !seen.has(item.toLowerCase())) {
      seen.add(item.toLowerCase());
      out.push(item);
    }
  }
  return out.slice(0, limit);
};

/**
 * The one-page brief from the case the patient chose to share. It reads only what the records or the patient wrote:
 * the patient's own symptoms, medicines as written, flagged results as the lab printed them, papers already in the
 * records, what is still to come, and the patient's top questions. It never carries a possible condition, a verdict
 * or advice, and states no allergy line (the full report, one tap away, holds the rest).
 */
export function briefFromCaseReport(report: CaseReport): ClinicBrief {
  const tests = report.test_cards.flatMap((g) => g.tests);
  const rx = report.prescription;
  const pending = [...(rx?.follow_up?.date ? [`Follow-up date written: ${rx.follow_up.date}`] : []), ...report.record_requests.map((r) => r.text.en)];
  const seen = new Set<string>();
  const results = tests
    .filter((t) => (t.colour === "amber" || t.colour === "red") && t.value)
    .filter((t) => {
      const sig = `${t.name.toLowerCase()}|${t.value}`;
      if (seen.has(sig)) return false;
      seen.add(sig);
      return true;
    })
    .slice(0, 8)
    .map((t) => ({ name: clean(t.name), value: clean(t.value), range: t.range ? clean(t.range) : undefined, date: t.date ? clean(t.date) : undefined }));
  return {
    reason: unique(report.symptoms.filter((s) => s.from === "you" || s.from === "both").map((s) => (s.label?.en ?? s.text.en).split(",")[0]), 3),
    medicines: unique(report.prescription_cards.map((m) => [m.name, m.dose, m.form].filter(Boolean).join(" ")), 12),
    results,
    done: unique([...tests.map((t) => (t.date ? `${t.name} (${t.date})` : t.name)), ...(rx?.date ? [`Prescription dated ${rx.date}`] : [])], 10),
    pending: unique(pending, 5),
    questions: unique([...report.questions.current].sort((a, b) => b.score - a.score).map((q) => q.text), 5),
  };
}
