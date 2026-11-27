import { decodeDoctorBrief, type DoctorBrief } from "@/domain/doctor-brief";
import {
  NoticeListSchema,
  ShareRevokedSchema,
  VisitBookingSchema,
  VisitShareSchema,
  VisitSlotListSchema,
  type NoticeList,
  type ShareRevoked,
  type VisitBooking,
  type VisitBookingInput,
  type VisitShare,
  type VisitSlot,
} from "@/domain/visit-patient";
import { effectiveApiMode } from "@/lib/environment";
import { createMockVisitPatientApi } from "@/mocks/visit-patient-mock";
import { invalidateQueries } from "../use-query";
import { ApiError, type HttpClient } from "./http/client";
import { defaultHttpClient } from "./http";
import {
  BookingCreatedWireSchema,
  CountWireSchema,
  decodeBookings,
  decodeNotices,
  decodeShareRevoked,
  decodeShares,
  decodeSlots,
  encodeBookingInput,
} from "./http/visit-patient";

/**
 * The patient's side of Visit Flow v2 (company/engineering/visit-flow-api.md). Kept apart from the big AdvisorApi so the
 * feature merges with few conflicts. While the server flag is off every route here answers 404.
 */
export interface VisitPatientApi {
  /** GET /visit/slots: only slots that still have room, no counts. Empty for a closed or unknown clinic. */
  getSlots(code: string, days?: number): Promise<VisitSlot[]>;
  /** POST /visit/bookings: a request for one slot; resolves to the booking id. */
  createBooking(input: VisitBookingInput): Promise<string>;
  /** GET /visit/bookings: newest first. */
  listBookings(): Promise<VisitBooking[]>;
  /** POST /visit/bookings/{id}/cancel */
  cancelBooking(id: string): Promise<void>;
  /** POST /visit/bookings/{id}/respond: accept or decline the clinic's other time. */
  respondToProposal(id: string, accept: boolean): Promise<void>;
  /** POST /visit/bookings/{id}/reschedule: a new time at the same clinic. It becomes a new request the clinic decides. */
  rescheduleBooking(id: string, slotStart: string): Promise<void>;
  /** GET /visit/shares: every case sent to a clinic by this account. */
  listShares(): Promise<VisitShare[]>;
  /** POST /visit/shares/{link}/revoke */
  revokeShare(linkId: string): Promise<ShareRevoked>;
  /** GET /notices?audience=patient */
  listNotices(opts?: { unreadOnly?: boolean; limit?: number }): Promise<NoticeList>;
  /** GET /notices/unread-count?audience=patient */
  unreadCount(): Promise<number>;
  /** POST /notices/read */
  markRead(ids: string[]): Promise<void>;
  /** POST /notices/read-all?audience=patient */
  markAllRead(): Promise<void>;
  /** GET /cases/{id}/doctor-brief: null when there is no finished analysis or the brief is switched off (404). */
  getDoctorBrief(caseId: string): Promise<DoctorBrief | null>;
}

const enc = encodeURIComponent;

export function createHttpVisitPatientApi(client: HttpClient): VisitPatientApi {
  return {
    async getSlots(code, days = 14) {
      return decodeSlots(await client.request("GET", `/visit/slots?code=${enc(code)}&days=${days}`));
    },
    async createBooking(input) {
      return BookingCreatedWireSchema.parse(await client.request("POST", "/visit/bookings", { body: encodeBookingInput(input) })).id;
    },
    async listBookings() {
      return decodeBookings(await client.request("GET", "/visit/bookings"));
    },
    async cancelBooking(id) {
      await client.request("POST", `/visit/bookings/${enc(id)}/cancel`);
    },
    async respondToProposal(id, accept) {
      await client.request("POST", `/visit/bookings/${enc(id)}/respond`, { body: { accept } });
    },
    async rescheduleBooking(id, slotStart) {
      await client.request("POST", `/visit/bookings/${enc(id)}/reschedule`, { body: { slot_start: slotStart } });
    },
    async listShares() {
      return decodeShares(await client.request("GET", "/visit/shares"));
    },
    async revokeShare(linkId) {
      return decodeShareRevoked(await client.request("POST", `/visit/shares/${enc(linkId)}/revoke`));
    },
    async listNotices(opts = {}) {
      const q = new URLSearchParams({ audience: "patient", unread_only: String(opts.unreadOnly ?? false), limit: String(opts.limit ?? 30) });
      return decodeNotices(await client.request("GET", `/notices?${q.toString()}`));
    },
    async unreadCount() {
      return CountWireSchema.parse(await client.request("GET", "/notices/unread-count?audience=patient")).count;
    },
    async markRead(ids) {
      if (ids.length === 0) return;
      await client.request("POST", "/notices/read", { body: { ids } });
    },
    async markAllRead() {
      await client.request("POST", "/notices/read-all?audience=patient");
    },
    async getDoctorBrief(caseId) {
      try {
        return decodeDoctorBrief(await client.request("GET", `/cases/${enc(caseId)}/doctor-brief`));
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) return null;
        throw e;
      }
    },
  };
}

const MUTATIONS: ReadonlySet<keyof VisitPatientApi> = new Set(["createBooking", "cancelBooking", "respondToProposal", "rescheduleBooking", "revokeShare", "markRead", "markAllRead"]);

/** Every response is checked against the domain schema before a screen sees it; a mutation refreshes the active queries. */
export function withVisitValidation(base: VisitPatientApi): VisitPatientApi {
  const wrapped: VisitPatientApi = {
    getSlots: async (c, d) => VisitSlotListSchema.parse(await base.getSlots(c, d)),
    createBooking: (i) => base.createBooking(i),
    listBookings: async () => (await base.listBookings()).map((b) => VisitBookingSchema.parse(b)),
    cancelBooking: (id) => base.cancelBooking(id),
    respondToProposal: (id, a) => base.respondToProposal(id, a),
    rescheduleBooking: (id, s) => base.rescheduleBooking(id, s),
    listShares: async () => (await base.listShares()).map((s) => VisitShareSchema.parse(s)),
    revokeShare: async (l) => ShareRevokedSchema.parse(await base.revokeShare(l)),
    listNotices: async (o) => NoticeListSchema.parse(await base.listNotices(o)),
    unreadCount: () => base.unreadCount(),
    markRead: (ids) => base.markRead(ids),
    markAllRead: () => base.markAllRead(),
    getDoctorBrief: (id) => base.getDoctorBrief(id),
  };
  return new Proxy(wrapped, {
    get(target, prop: string) {
      const key = prop as keyof VisitPatientApi;
      const value = target[key];
      if (typeof value !== "function" || !MUTATIONS.has(key)) return value;
      return async (...args: unknown[]) => {
        const result = await (value as (...a: unknown[]) => Promise<unknown>).apply(target, args);
        invalidateQueries();
        return result;
      };
    },
  });
}

/** Same rule as the main client: the HTTP boundary only where NEXT_PUBLIC_API_MODE=http is allowed, the in-browser mock otherwise. */
export const visitApi: VisitPatientApi = withVisitValidation(
  effectiveApiMode() === "http" ? createHttpVisitPatientApi(defaultHttpClient()) : createMockVisitPatientApi(),
);
