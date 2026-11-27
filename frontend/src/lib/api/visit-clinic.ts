import type { VisitClinicApi } from "@/domain/visit-clinic";
import { createVisitClinicMock } from "@/mocks/visit-clinic-mock";
import { effectiveApiMode } from "@/lib/environment";
import { invalidateQueries } from "../use-query";
import { ApiError, type HttpClient } from "./http/client";
import { decodeDoctorBrief } from "@/domain/doctor-brief";
import { defaultHttpClient } from "./http";
import {
  ClosureSetWireSchema,
  ClosuresWireSchema,
  CountWireSchema,
  InviteCreatedWireSchema,
  decodeAvailability,
  decodeBlocks,
  decodeBookingHealth,
  decodeBookings,
  decodeClinicSlots,
  decodeInvites,
  decodeMembers,
  decodeNotices,
  decodeProfile,
  decodeRoles,
  decodeSettings,
  encodeAvailability,
  encodeProfile,
  encodeSettings,
} from "./visit-clinic-wire";

const enc = encodeURIComponent;

/** Only send an optional text when there is one: the API rejects an explicit null and an empty note. */
const noteBody = (note?: string) => (note && note.trim() ? { note: note.trim().slice(0, 200) } : undefined);

/** The clinic side of Visit Flow v2 over the HTTP client. Every route answers 404 while the server flag is off. */
export function createHttpVisitClinicApi(client: HttpClient): VisitClinicApi {
  const base = (pid: string) => `/clinic/${enc(pid)}`;
  const visit = (pid: string) => `${base(pid)}/visit`;
  const act = (pid: string, id: string, what: string, body?: unknown) => client.request("POST", `${visit(pid)}/bookings/${enc(id)}/${what}`, body === undefined ? {} : { body }).then(() => undefined);
  return {
    async getRoles() {
      return decodeRoles(await client.request("GET", "/clinic-roles"));
    },
    async listBookings(pid, q = {}) {
      const p = new URLSearchParams();
      if (q.status) p.set("status", q.status);
      if (q.from) p.set("from", q.from);
      if (q.to) p.set("to", q.to);
      p.set("limit", String(q.limit ?? 200));
      return decodeBookings(await client.request("GET", `${visit(pid)}/bookings?${p.toString()}`));
    },
    confirm: (pid, id, note) => act(pid, id, "confirm", noteBody(note)),
    decline: (pid, id, note) => act(pid, id, "decline", noteBody(note)),
    propose: (pid, id, slotStart, note) => act(pid, id, "propose", { slot_start: slotStart, ...noteBody(note) }),
    cancel: (pid, id, note) => act(pid, id, "cancel", noteBody(note)),
    attendance: (pid, id, attendance) => act(pid, id, "attendance", { attendance }),
    block: (pid, id, blocked) => act(pid, id, "block", { blocked }),
    async listBlocks(pid) {
      return decodeBlocks(await client.request("GET", `${visit(pid)}/blocks`));
    },
    /** The brief the patient saw when they asked, stored by the server with the request. 404 = access withdrawn (revoked, ended, expired). */
    async getBrief(pid, bookingId, opts = {}) {
      try {
        const wire = await client.request("GET", `${visit(pid)}/bookings/${enc(bookingId)}/brief${opts.open ? "?open=true" : ""}`);
        return decodeDoctorBrief(wire);
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) return null;
        throw e;
      }
    },
    async getProfile(pid) {
      return decodeProfile(await client.request("GET", `${visit(pid)}/profile`));
    },
    async putProfile(pid, profile) {
      await client.request("PUT", `${visit(pid)}/profile`, { body: encodeProfile(profile) });
    },
    async getSettings(pid) {
      return decodeSettings(await client.request("GET", `${visit(pid)}/settings`));
    },
    async putSettings(pid, s) {
      await client.request("PUT", `${visit(pid)}/settings`, { body: encodeSettings(s) });
    },
    async getAvailability(pid) {
      return decodeAvailability(await client.request("GET", `${visit(pid)}/availability`));
    },
    async putAvailability(pid, windows) {
      await client.request("PUT", `${visit(pid)}/availability`, { body: encodeAvailability(windows) });
    },
    async getClosures(pid) {
      return ClosuresWireSchema.parse(await client.request("GET", `${visit(pid)}/closures`)).days;
    },
    async setClosure(pid, day, closed) {
      const w = ClosureSetWireSchema.parse(await client.request("PUT", `${visit(pid)}/closures/${enc(day)}`, { body: { closed } }));
      return { affectedBookings: w.affected_bookings };
    },
    async getClinicSlots(pid, days = 14) {
      return decodeClinicSlots(await client.request("GET", `${visit(pid)}/slots?days=${days}`));
    },
    async listMembers(pid) {
      return decodeMembers(await client.request("GET", `${base(pid)}/members`));
    },
    async setMemberRole(pid, userId, role) {
      await client.request("PUT", `${base(pid)}/members/${enc(userId)}/role`, { body: { role } });
    },
    async removeMember(pid, userId) {
      await client.request("DELETE", `${base(pid)}/members/${enc(userId)}`);
    },
    async listInvites(pid) {
      return decodeInvites(await client.request("GET", `${base(pid)}/invites`));
    },
    async createInvite(pid, email, role) {
      return InviteCreatedWireSchema.parse(await client.request("POST", `${base(pid)}/invites`, { body: { email: email.trim().toLowerCase(), role } })).id;
    },
    async deleteInvite(pid, inviteId) {
      await client.request("DELETE", `${base(pid)}/invites/${enc(inviteId)}`);
    },
    async listNotices(opts = {}) {
      const p = new URLSearchParams({ audience: "clinic", unread_only: String(opts.unreadOnly ?? false), limit: String(opts.limit ?? 30) });
      return decodeNotices(await client.request("GET", `/notices?${p.toString()}`));
    },
    async markNoticesRead(ids) {
      if (ids.length === 0) return;
      CountWireSchema.parse(await client.request("POST", "/notices/read", { body: { ids: ids.slice(0, 100) } }));
    },
    async markAllNoticesRead() {
      CountWireSchema.parse(await client.request("POST", "/notices/read-all?audience=clinic"));
    },
    async adminBookingHealth(days = 30) {
      return decodeBookingHealth(await client.request("GET", `/admin/visit/booking-health?days=${days}`));
    },
    async adminAddMember(pid, email) {
      await client.request("PUT", `/admin/partners/${enc(pid)}/members`, { body: { email: email.trim() } });
    },
    async adminSetPlan(pid, input) {
      await client.request("PUT", `/admin/partners/${enc(pid)}/subscription`, {
        body: { subscription_tier: input.subscriptionTier, monthly_price_inr: input.monthlyPriceInr, subscription_status: input.subscriptionStatus },
      });
    },
  };
}

const MUTATIONS: ReadonlySet<string> = new Set([
  "confirm", "decline", "propose", "cancel", "attendance", "block", "putSettings", "putAvailability", "putProfile", "setClosure",
  "setMemberRole", "removeMember", "createInvite", "deleteInvite", "markNoticesRead", "markAllNoticesRead", "adminAddMember", "adminSetPlan",
]);

/** After any change, refresh every active query so the queue, the day view and the badge agree with the server. */
function withInvalidation(base: VisitClinicApi): VisitClinicApi {
  return new Proxy(base, {
    get(target, prop: string) {
      const value = (target as unknown as Record<string, unknown>)[prop];
      if (typeof value !== "function" || !MUTATIONS.has(prop)) return value;
      return async (...args: unknown[]) => {
        const result = await (value as (...a: unknown[]) => Promise<unknown>).apply(target, args);
        invalidateQueries();
        return result;
      };
    },
  });
}

let instance: VisitClinicApi | undefined;

/** The implementation the clinic screens use: the in-browser sample unless the build is wired to the backend. */
function resolve(): VisitClinicApi {
  instance ??= withInvalidation(effectiveApiMode() === "http" ? createHttpVisitClinicApi(defaultHttpClient()) : createVisitClinicMock());
  return instance;
}

export const visitClinicApi: VisitClinicApi = new Proxy({} as VisitClinicApi, {
  get: (_t, prop: string) => (resolve() as unknown as Record<string, unknown>)[prop],
});
