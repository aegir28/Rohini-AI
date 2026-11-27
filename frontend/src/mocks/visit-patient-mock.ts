import type { DoctorBrief } from "@/domain/doctor-brief";
import type { NoticeType, VisitBooking, VisitBookingInput, VisitNotice, VisitShare, VisitSlot } from "@/domain/visit-patient";
import type { VisitPatientApi } from "@/lib/api/visit-patient";
import { ApiError } from "@/lib/api/http/client";

/**
 * In-browser stand-in for the Visit Flow v2 patient API (synthetic data only). It follows the documented rules: a slot
 * is held by a waiting request; one waiting or upcoming booking per clinic; 3 waiting at once; consent version must be
 * current; a cancelled or declined booking releases the slot and ends the share. A clinic code that starts with NOSLOT
 * has no free time. Tests drive the clinic's answers with `mockVisit`.
 */
const IST_MS = 5.5 * 3600_000;
const CURRENT_CONSENT = "vf2.1";
const HOUR = 3600_000;
/** A made-up address the mock clinic "typed in its profile" (synthetic). */
export const MOCK_ADDRESS = "12 Example Road, Indore";

type Held = { booking: VisitBooking; code: string; linkId: string };

type State = { held: Held[]; notices: VisitNotice[]; seq: number };
let state: State = { held: [], notices: [], seq: 0 };

function nextId(prefix: string): string {
  state.seq += 1;
  return `${prefix}-${state.seq}`;
}

/** Clinic slots on the next three days (from tomorrow), 10:00 to 12:30 every 30 minutes, India time. */
export function mockSlotsFor(code: string, now = Date.now()): VisitSlot[] {
  if (code.toUpperCase().startsWith("NOSLOT")) return [];
  const ist = new Date(now + IST_MS);
  const out: VisitSlot[] = [];
  for (let d = 1; d <= 3; d++) {
    const dayStart = Date.UTC(ist.getUTCFullYear(), ist.getUTCMonth(), ist.getUTCDate() + d, 10, 0) - IST_MS;
    for (let i = 0; i < 6; i++) {
      const s = dayStart + i * 30 * 60_000;
      out.push({ start: new Date(s).toISOString().replace(".000Z", "+00:00"), end: new Date(s + 30 * 60_000).toISOString().replace(".000Z", "+00:00") });
    }
  }
  const taken = new Set(state.held.filter((h) => h.code === code && ["requested", "proposed_other_time", "confirmed"].includes(h.booking.status)).map((h) => h.booking.slotStart));
  return out.filter((s) => !taken.has(s.start));
}

const TITLES: Record<NoticeType, string> = {
  new_request: "New appointment request",
  confirmed: "Appointment confirmed",
  declined: "Request declined",
  proposed_other_time: "Another time suggested",
  proposal_accepted: "Time accepted",
  proposal_declined: "Time declined",
  cancelled_by_patient: "Appointment cancelled",
  cancelled_by_clinic: "Appointment cancelled",
  expired: "Request expired",
  share_revoked: "Sharing stopped",
  rescheduled: "Appointment time changed",
};

function addNotice(type: NoticeType, booking: VisitBooking) {
  state.notices.unshift({
    id: nextId("notice"),
    audience: "patient",
    type,
    title: TITLES[type],
    body: `${booking.clinicLabel}: ${TITLES[type]}.`,
    params: { clinic: booking.clinicLabel, at: booking.slotStart },
    deepLink: `/appointments?booking=${booking.id}`,
    createdAt: new Date().toISOString(),
    read: false,
  });
}

function end(h: Held, status: VisitBooking["status"]) {
  h.booking = { ...h.booking, status, shareActive: false, clinicPhone: undefined };
}

const SAMPLE_BRIEF: DoctorBrief = {
  reason: ["Cough for two weeks"],
  medicines: ["Cetirizine 10 mg tablet"],
  conditions: [],
  allergies: [],
  allergiesNoneKnown: true,
  results: [{ name: "Haemoglobin", value: "10.8 g/dL", range: "12 to 15", date: "2026-11-02" }],
  done: ["Blood test, 2026-11-02"],
  pending: [],
  questions: ["Is this follow-up needed?"],
};

/** Test and demo controls for what the clinic does. Not part of the API. */
export const mockVisit = {
  reset() {
    state = { held: [], notices: [], seq: 0 };
  },
  /** The clinic confirms the newest waiting booking (or the given one). */
  confirm(id?: string) {
    const h = pick(id);
    h.booking = { ...h.booking, status: "confirmed", clinicPhone: "+919800011122", clinicAddress: MOCK_ADDRESS, reply: "Come at the time shown" };
    addNotice("confirmed", h.booking);
  },
  decline(id?: string) {
    const h = pick(id);
    end(h, "declined");
    addNotice("declined", h.booking);
  },
  /** The clinic suggests another time: one hour later. */
  propose(id?: string) {
    const h = pick(id);
    const start = new Date(new Date(h.booking.slotStart).getTime() + HOUR);
    h.booking = {
      ...h.booking,
      status: "proposed_other_time",
      requestedStart: h.booking.requestedStart ?? h.booking.slotStart,
      slotStart: start.toISOString().replace(".000Z", "+00:00"),
      slotEnd: new Date(start.getTime() + 30 * 60_000).toISOString().replace(".000Z", "+00:00"),
    };
    addNotice("proposed_other_time", h.booking);
  },
  expire(id?: string) {
    const h = pick(id);
    end(h, "expired");
    addNotice("expired", h.booking);
  },
  bookings(): VisitBooking[] {
    return state.held.map((h) => h.booking);
  },
};

function pick(id?: string): Held {
  const h = id ? state.held.find((x) => x.booking.id === id) : state.held[0];
  if (!h) throw new Error("no such mock booking");
  return h;
}

const conflict = (reason: string) => new ApiError(409, "CONFLICT", "That did not go through.", "req_mock", { reason });

export function createMockVisitPatientApi(): VisitPatientApi {
  return {
    async getSlots(code) {
      return mockSlotsFor(code);
    },
    async createBooking(input: VisitBookingInput) {
      if (input.consentVersion !== CURRENT_CONSENT) {
        throw new ApiError(422, "VALIDATION_ERROR", "Outdated", "req_mock", { reason: "consent_version_outdated", current: CURRENT_CONSENT });
      }
      if (input.share.brief && !(input.caseId && input.runId)) throw new ApiError(422, "VALIDATION_ERROR", "Invalid", "req_mock", { reason: "share_invalid" });
      const alive = state.held.filter((h) => ["requested", "proposed_other_time", "confirmed"].includes(h.booking.status));
      if (alive.some((h) => h.code === input.code)) throw conflict("already_requested_here");
      if (alive.filter((h) => h.booking.status !== "confirmed").length >= 3) throw conflict("too_many_pending");
      if (!mockSlotsFor(input.code).some((s) => s.start === input.slotStart)) throw conflict("slot_unavailable");
      const now = Date.now();
      const slotMs = new Date(input.slotStart).getTime();
      const id = nextId("booking");
      const linkId = nextId("link");
      const booking: VisitBooking = {
        id,
        clinicLabel: input.code === "NARAYANABGLR" ? "Narayana Health City" : `Clinic ${input.code}`,
        slotStart: input.slotStart,
        slotEnd: new Date(slotMs + 30 * 60_000).toISOString().replace(".000Z", "+00:00"),
        status: "requested",
        expiresAt: new Date(Math.min(now + 24 * HOUR, slotMs)).toISOString().replace(".000Z", "+00:00"),
        shareBrief: input.share.brief,
        shareContact: input.share.contact,
        shareExpiresAt: new Date(now + input.share.days * 24 * HOUR).toISOString().replace(".000Z", "+00:00"),
        shareActive: input.share.brief,
        linkId: input.share.brief ? linkId : undefined,
        createdAt: new Date(now).toISOString().slice(0, 10),
        clinicCode: input.code,
      };
      state.held.unshift({ booking, code: input.code, linkId });
      return id;
    },
    async listBookings() {
      return state.held.map((h) => h.booking);
    },
    async cancelBooking(id) {
      const h = state.held.find((x) => x.booking.id === id);
      if (!h || !["requested", "proposed_other_time", "confirmed"].includes(h.booking.status)) throw new ApiError(404, "NOT_FOUND", "Not found", "req_mock");
      end(h, "cancelled_by_patient");
    },
    async rescheduleBooking(id, slotStart) {
      const h = state.held.find((x) => x.booking.id === id);
      if (!h || !["requested", "confirmed"].includes(h.booking.status)) throw new ApiError(404, "NOT_FOUND", "Not found", "req_mock");
      if (slotStart === h.booking.slotStart || !mockSlotsFor(h.code).some((s) => s.start === slotStart)) throw conflict("slot_unavailable");
      const slotMs = new Date(slotStart).getTime();
      // The same booking moves to the new time and is a request again: the old time is released and the clinic decides again.
      h.booking = {
        ...h.booking,
        status: "requested",
        requestedStart: undefined,
        reply: undefined,
        clinicPhone: undefined,
        clinicAddress: undefined,
        slotStart,
        slotEnd: new Date(slotMs + 30 * 60_000).toISOString().replace(".000Z", "+00:00"),
        expiresAt: new Date(Math.min(Date.now() + 24 * HOUR, slotMs)).toISOString().replace(".000Z", "+00:00"),
      };
    },
    async respondToProposal(id, accept) {
      const h = state.held.find((x) => x.booking.id === id);
      if (!h || h.booking.status !== "proposed_other_time") throw new ApiError(404, "NOT_FOUND", "Not found", "req_mock");
      if (accept) h.booking = { ...h.booking, status: "confirmed", clinicPhone: "+919800011122", clinicAddress: MOCK_ADDRESS };
      else end(h, "cancelled_by_patient");
    },
    async listShares() {
      return state.held
        .filter((h) => h.booking.shareBrief)
        .map((h): VisitShare => ({
          linkId: h.linkId,
          clinicLabel: h.booking.clinicLabel,
          bookingId: h.booking.id,
          bookingStatus: h.booking.status,
          createdAt: h.booking.createdAt,
          expiresAt: h.booking.shareExpiresAt ?? h.booking.createdAt,
          // cancelling, declining, expiry and a revoke all end the share on purpose, as the server does
          revokedAt: h.booking.shareActive ? undefined : new Date().toISOString().replace(".000Z", "+00:00"),
          active: h.booking.shareActive,
          viewCount: 0,
        }));
    },
    async revokeShare(linkId) {
      const h = state.held.find((x) => x.linkId === linkId && x.booking.shareActive);
      if (!h) throw new ApiError(404, "NOT_FOUND", "Not found", "req_mock");
      const cancelled = ["requested", "proposed_other_time", "confirmed"].includes(h.booking.status);
      if (cancelled) end(h, "cancelled_by_patient");
      else h.booking = { ...h.booking, shareActive: false };
      return { bookingCancelled: cancelled, bookingId: h.booking.id };
    },
    async listNotices(opts = {}) {
      const items = state.notices.filter((n) => !opts.unreadOnly || !n.read).slice(0, opts.limit ?? 30);
      return { items, unread: state.notices.filter((n) => !n.read).length };
    },
    async unreadCount() {
      return state.notices.filter((n) => !n.read).length;
    },
    async markRead(ids) {
      state.notices = state.notices.map((n) => (ids.includes(n.id) ? { ...n, read: true } : n));
    },
    async markAllRead() {
      state.notices = state.notices.map((n) => ({ ...n, read: true }));
    },
    async getDoctorBrief() {
      return SAMPLE_BRIEF;
    },
  };
}
