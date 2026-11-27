import type { DoctorBrief } from "@/domain/doctor-brief";
/**
 * Visit Flow v2, the clinic side: domain types (camelCase, optional = undefined). The wire shapes and decoders live in
 * `@/lib/api/visit-clinic-wire`. Times are real instants (ISO with an offset); the screens show them in Asia/Kolkata.
 */
export type VisitStatus =
  | "requested"
  | "confirmed"
  | "declined"
  | "proposed_other_time"
  | "cancelled_by_patient"
  | "cancelled_by_clinic"
  | "expired"
  | "completed"
  | "no_show";

export type ClinicRole = "owner" | "doctor" | "staff";
export type PatientSex = "female" | "male" | "other";
export type NoticeType =
  | "new_request"
  | "confirmed"
  | "declined"
  | "proposed_other_time"
  | "proposal_accepted"
  | "proposal_declined"
  | "cancelled_by_patient"
  | "cancelled_by_clinic"
  | "expired"
  | "share_revoked"
  | "rescheduled";

/** A request or booking as the clinic sees it. Patient details are present only as far as the patient shared them. */
export interface ClinicBooking {
  id: string;
  status: VisitStatus;
  slotStart: string;
  slotEnd: string;
  requestedStart?: string;
  isNewPatient: boolean;
  reply?: string;
  expiresAt: string;
  answeredAt?: string;
  createdAt: string;
  /** The brief: present only while the share is valid. Absent means "access withdrawn" or never shared. */
  linkId?: string;
  patientName?: string;
  patientAge?: number;
  patientSex?: PatientSex;
  bookedFor?: "self" | "someone_else";
  patientContact?: string;
  consentVersion?: string;
  shareBrief: boolean;
  shareContact: boolean;
  shareExpiresAt?: string;
  patientBlocked: boolean;
}

export interface VisitBlock {
  id: string;
  bookingId?: string;
  patientName?: string;
  blockedAt: string;
}

export interface BookingSettings {
  slotMinutes: 10 | 15 | 20 | 30 | 45 | 60;
  capacity: number;
  horizonDays: number;
  minNoticeMinutes: number;
  /** How long a request waits for an answer, in hours: the clinic's answer-time promise. */
  expiryHours: number;
  timezone: "Asia/Kolkata";
}

/** weekday 0 = Monday ... 6 = Sunday; times are "HH:MM" in India time. */
export interface AvailabilityWindow {
  weekday: number;
  start: string;
  end: string;
}

export interface ClinicSlot {
  start: string;
  end: string;
  held: number;
  capacity: number;
}

export interface ClinicMember {
  userId: string;
  email: string;
  role: ClinicRole;
  isMe: boolean;
}

export interface ClinicInvite {
  id: string;
  email: string;
  role: ClinicRole;
  createdAt: string;
  expiresAt: string;
}

export interface ClinicNotice {
  id: string;
  partnerId?: string;
  type: NoticeType;
  title: string;
  body: string;
  deepLink: string;
  createdAt: string;
  read: boolean;
  /** The clinic's name and the time (an instant), for writing the notice in the clinic's language. */
  params?: { clinic?: string; at?: string };
}

export interface NoticeFeed {
  items: ClinicNotice[];
  unread: number;
}

export interface BookingHealthRow {
  partnerId: string;
  clinicLabel: string;
  requests: number;
  answeredWithin24h: number;
  unanswered: number;
  confirmed: number;
  declined: number;
  cancelled: number;
  expired: number;
  completed: number;
  noShow: number;
}

/**
 * The one-page brief shown to the doctor: the SAME snapshot the patient was shown when they asked, taken by the server
 * at request time and stored with the request (`GET /clinic/{id}/visit/bookings/{id}/brief`). Facts as written in the
 * records, never a possible condition, a source link or advice. Nothing is derived in the browser.
 */
export type ClinicBrief = DoctorBrief;

/** What a clinic says about itself; owners edit it, patients see the speciality and the address. */
export interface ClinicProfileData {
  speciality?: string;
  address?: string;
  phone?: string;
  languages: string[];
  description?: string;
}

export type AdminSubscriptionInput = {
  subscriptionTier: "solo_doctor" | "clinic" | "hospital";
  monthlyPriceInr: number;
  subscriptionStatus: "active" | "cancelled";
};

/** Everything the clinic screens call. One implementation talks to the API, one is the in-browser sample. */
export interface VisitClinicApi {
  getRoles(): Promise<{ partnerId: string; role: ClinicRole }[]>;
  listBookings(partnerId: string, query?: { status?: VisitStatus; from?: string; to?: string; limit?: number }): Promise<ClinicBooking[]>;
  confirm(partnerId: string, id: string, note?: string): Promise<void>;
  decline(partnerId: string, id: string, note?: string): Promise<void>;
  propose(partnerId: string, id: string, slotStart: string, note?: string): Promise<void>;
  cancel(partnerId: string, id: string, note?: string): Promise<void>;
  attendance(partnerId: string, id: string, attendance: "came" | "no_show"): Promise<void>;
  block(partnerId: string, id: string, blocked: boolean): Promise<void>;
  listBlocks(partnerId: string): Promise<VisitBlock[]>;
  /** The stored snapshot. `open` counts one "opened" for the patient (the request page); list cards do not. Null: access withdrawn. */
  getBrief(partnerId: string, bookingId: string, opts?: { open?: boolean }): Promise<ClinicBrief | null>;
  getProfile(partnerId: string): Promise<ClinicProfileData>;
  putProfile(partnerId: string, profile: ClinicProfileData): Promise<void>;
  getSettings(partnerId: string): Promise<BookingSettings>;
  putSettings(partnerId: string, s: BookingSettings): Promise<void>;
  getAvailability(partnerId: string): Promise<AvailabilityWindow[]>;
  putAvailability(partnerId: string, windows: AvailabilityWindow[]): Promise<void>;
  getClosures(partnerId: string): Promise<string[]>;
  setClosure(partnerId: string, day: string, closed: boolean): Promise<{ affectedBookings: number }>;
  getClinicSlots(partnerId: string, days?: number): Promise<ClinicSlot[]>;
  listMembers(partnerId: string): Promise<ClinicMember[]>;
  setMemberRole(partnerId: string, userId: string, role: ClinicRole): Promise<void>;
  removeMember(partnerId: string, userId: string): Promise<void>;
  listInvites(partnerId: string): Promise<ClinicInvite[]>;
  createInvite(partnerId: string, email: string, role: ClinicRole): Promise<string>;
  deleteInvite(partnerId: string, inviteId: string): Promise<void>;
  listNotices(opts?: { unreadOnly?: boolean; limit?: number }): Promise<NoticeFeed>;
  markNoticesRead(ids: string[]): Promise<void>;
  markAllNoticesRead(): Promise<void>;
  adminBookingHealth(days?: number): Promise<{ days: number; clinics: BookingHealthRow[] }>;
  adminAddMember(partnerId: string, email: string): Promise<void>;
  adminSetPlan(partnerId: string, input: AdminSubscriptionInput): Promise<void>;
}
