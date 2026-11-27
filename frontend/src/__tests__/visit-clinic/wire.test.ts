import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { ApiError, type HttpClient } from "@/lib/api/http/client";
import { createHttpVisitClinicApi } from "@/lib/api/visit-clinic";
import {
  ClinicBookingWireSchema,
  decodeBookingHealth,
  decodeBookings,
  decodeMembers,
  decodeNotices,
  decodeSettings,
  encodeAvailability,
  encodeSettings,
} from "@/lib/api/visit-clinic-wire";

const BOOKING = { id: "b1", status: "requested", slot_start: "2026-12-01T04:30:00+00:00", slot_end: "2026-12-01T04:45:00+00:00", is_new_patient: true, expires_at: "2026-12-02T04:30:00+00:00", created_at: "2026-11-30T04:30:00+00:00", share_brief: true, share_contact: false, patient_blocked: false };

describe("decoders", () => {
  it("reads a booking: optional fields absent become undefined and the patient block is camelCased", () => {
    const [b] = decodeBookings({ items: [{ ...BOOKING, patient_name: "Asha K", patient_age: 41, patient_sex: "female", link_id: "l1" }] });
    expect(b).toMatchObject({ id: "b1", patientName: "Asha K", patientAge: 41, patientSex: "female", linkId: "l1", slotStart: BOOKING.slot_start });
    expect(decodeBookings({ items: [BOOKING] })[0].patientName).toBeUndefined();
  });
  it("refuses an explicit null, an unknown field and an unknown status (optional means absent)", () => {
    expect(() => decodeBookings({ items: [{ ...BOOKING, reply: null }] })).toThrow();
    expect(() => decodeBookings({ items: [{ ...BOOKING, surprise: 1 }] })).toThrow();
    expect(() => decodeBookings({ items: [{ ...BOOKING, status: "cancelled" }] })).toThrow();
    expect(ClinicBookingWireSchema.safeParse({ ...BOOKING, patient_age: 121 }).success).toBe(false);
  });
  it("reads settings both ways", () => {
    const wire = { slot_minutes: 15, capacity: 1, horizon_days: 14, min_notice_minutes: 60, expiry_hours: 24, timezone: "Asia/Kolkata" };
    const s = decodeSettings(wire);
    expect(s).toEqual({ slotMinutes: 15, capacity: 1, horizonDays: 14, minNoticeMinutes: 60, expiryHours: 24, timezone: "Asia/Kolkata" });
    expect(encodeSettings(s)).toEqual(wire);
    expect(() => decodeSettings({ ...wire, slot_minutes: 25 })).toThrow();
  });
  it("sends only the four window fields", () => {
    expect(encodeAvailability([{ weekday: 0, start: "10:00", end: "13:00", extra: 1 } as never])).toEqual({ windows: [{ weekday: 0, start: "10:00", end: "13:00" }] });
  });
  it("reads members, notices and booking health", () => {
    expect(decodeMembers({ members: [{ user_id: "u1", email: "a@example.com", role: "owner", is_me: true }] })[0]).toEqual({ userId: "u1", email: "a@example.com", role: "owner", isMe: true });
    const feed = decodeNotices({ items: [{ id: "n1", audience: "clinic", partner_id: "p1", type: "new_request", title: "t", body: "b", deep_link: "/clinic?partner=p1&request=b1", created_at: "2026-12-01T04:30:00+00:00", read: false }], unread: 1 });
    expect(feed.unread).toBe(1);
    expect(feed.items[0]).toMatchObject({ partnerId: "p1", deepLink: "/clinic?partner=p1&request=b1" });
    const health = decodeBookingHealth({ days: 30, clinics: [{ partner_id: "p1", clinic_label: "C", requests: 10, answered_within_24h: 7, unanswered: 2, confirmed: 5, declined: 1, cancelled: 1, expired: 2, completed: 3, no_show: 1 }] });
    expect(health.clinics[0]).toMatchObject({ answeredWithin24h: 7, noShow: 1 });
  });
});

interface Call { method: string; path: string; body?: unknown }
function recorder(replies: Record<string, unknown> = {}) {
  const calls: Call[] = [];
  const client: HttpClient = {
    async request(method, path, options) {
      calls.push({ method, path, body: options?.body });
      const key = Object.keys(replies).find((k) => `${method} ${path}`.startsWith(k));
      return key ? replies[key] : undefined;
    },
    async requestBlob() {
      throw new Error("not used");
    },
  };
  return { calls, api: createHttpVisitClinicApi(client) };
}

describe("the HTTP client", () => {
  it("builds the right requests and bodies", async () => {
    const { calls, api } = recorder({
      "GET /clinic/P1/visit/bookings": { items: [] },
      "POST /clinic/P1/invites": { id: "i1" },
      "PUT /clinic/P1/visit/closures": { affected_bookings: 2 },
      "POST /notices/read": { count: 1 },
    });
    await api.listBookings("P1", { status: "requested", limit: 50 });
    await api.confirm("P1", "B1");
    await api.confirm("P1", "B1", "  Come at 10:30  ");
    await api.decline("P1", "B1");
    await api.propose("P1", "B1", "2026-12-01T10:30:00+05:30", "Sorry");
    await api.cancel("P1", "B1", "x".repeat(300));
    await api.attendance("P1", "B1", "no_show");
    await api.block("P1", "B1", true);
    expect(await api.setClosure("P1", "2026-12-25", true)).toEqual({ affectedBookings: 2 });
    expect(await api.createInvite("P1", " Doc@Example.com ", "staff")).toBe("i1");
    await api.markNoticesRead(["n1"]);
    await api.markNoticesRead([]);
    const by = (m: string, p: string) => calls.filter((c) => c.method === m && c.path === p);
    expect(calls[0]).toEqual({ method: "GET", path: "/clinic/P1/visit/bookings?status=requested&limit=50", body: undefined });
    expect(by("POST", "/clinic/P1/visit/bookings/B1/confirm")[0].body).toBeUndefined(); // an optional note is absent, never null
    expect(by("POST", "/clinic/P1/visit/bookings/B1/confirm")[1].body).toEqual({ note: "Come at 10:30" });
    expect(by("POST", "/clinic/P1/visit/bookings/B1/propose")[0].body).toEqual({ slot_start: "2026-12-01T10:30:00+05:30", note: "Sorry" });
    expect((by("POST", "/clinic/P1/visit/bookings/B1/cancel")[0].body as { note: string }).note).toHaveLength(200);
    expect(by("POST", "/clinic/P1/visit/bookings/B1/attendance")[0].body).toEqual({ attendance: "no_show" });
    expect(by("POST", "/clinic/P1/visit/bookings/B1/block")[0].body).toEqual({ blocked: true });
    expect(by("PUT", "/clinic/P1/visit/closures/2026-12-25")[0].body).toEqual({ closed: true });
    expect(by("POST", "/clinic/P1/invites")[0].body).toEqual({ email: "doc@example.com", role: "staff" });
    expect(by("POST", "/notices/read")).toHaveLength(1); // an empty list is not sent
  });
  it("asks for the clinic's own notices only, and marks only the clinic audience read", async () => {
    const { calls, api } = recorder({ "GET /notices": { items: [], unread: 0 }, "POST /notices/read-all": { count: 0 } });
    await api.listNotices({ limit: 20 });
    await api.markAllNoticesRead();
    expect(calls[0].path).toBe("/notices?audience=clinic&unread_only=false&limit=20");
    expect(calls[1].path).toBe("/notices/read-all?audience=clinic");
  });
  it("reads the brief from the clinic's own route (the stored snapshot), not by deriving it from the case", async () => {
    const wire = { reason: ["Cough"], medicines: [], conditions: [], allergies: [], allergies_none_known: true, results: [], done: [], pending: [], questions: [] };
    const { calls, api } = recorder({ "GET /clinic/P1/visit/bookings/B1/brief": wire });
    const brief = await api.getBrief("P1", "B1");
    await api.getBrief("P1", "B1", { open: true });
    expect(calls.map((c) => c.path)).toEqual(["/clinic/P1/visit/bookings/B1/brief", "/clinic/P1/visit/bookings/B1/brief?open=true"]);
    expect(brief?.reason).toEqual(["Cough"]);
    expect(brief?.allergiesNoneKnown).toBe(true);
    expect(calls.some((c) => c.path.includes("/inbox/"))).toBe(false);
  });
  it("treats 404 on the brief as access withdrawn and any other failure as an error", async () => {
    const gone: HttpClient = { request: async () => { throw new ApiError(404, "NOT_FOUND", "x", "r"); }, requestBlob: async () => new Blob() };
    expect(await createHttpVisitClinicApi(gone).getBrief("P1", "B1")).toBeNull();
    const broken: HttpClient = { request: async () => { throw new ApiError(500, "INTERNAL", "x", "r"); }, requestBlob: async () => new Blob() };
    await expect(createHttpVisitClinicApi(broken).getBrief("P1", "B1")).rejects.toThrow();
  });
  it("reads and replaces the clinic profile; an empty field is left out, never null", async () => {
    const { calls, api } = recorder({ "GET /clinic/P1/visit/profile": { speciality: "Orthopaedics", languages: ["Hindi"] }, "PUT /clinic/P1/visit/profile": undefined });
    expect(await api.getProfile("P1")).toEqual({ speciality: "Orthopaedics", address: undefined, phone: undefined, languages: ["Hindi"], description: undefined });
    await api.putProfile("P1", { speciality: " Orthopaedics ", address: "", languages: ["Hindi", " "], description: undefined });
    const put = calls.find((c) => c.method === "PUT");
    expect(put?.body).toEqual({ languages: ["Hindi"], speciality: "Orthopaedics" });
  });
  it("sends the admin calls to the existing owner routes", async () => {
    const { calls, api } = recorder();
    await api.adminAddMember("P1", " doc@example.com ");
    await api.adminSetPlan("P1", { subscriptionTier: "clinic", monthlyPriceInr: 999, subscriptionStatus: "active" });
    expect(calls).toEqual([
      { method: "PUT", path: "/admin/partners/P1/members", body: { email: "doc@example.com" } },
      { method: "PUT", path: "/admin/partners/P1/subscription", body: { subscription_tier: "clinic", monthly_price_inr: 999, subscription_status: "active" } },
    ]);
  });
});

describe("every route the client calls exists on the backend (committed API surface)", () => {
  const surface = JSON.parse(readFileSync(fileURLToPath(new URL("../../../../backend/tests/fixtures/api-surface.json", import.meta.url)), "utf8")) as { paths: Record<string, string[]> };
  const known = new Set(Object.entries(surface.paths).flatMap(([p, methods]) => methods.map((m) => `${m.toUpperCase()} ${p.replace(/^\/api\/v1/, "").replace(/\{[^}]+\}/g, "{}")}`)));

  it("covers each method of the client", async () => {
    const { calls, api } = recorder({
      "GET /clinic-roles": { roles: [] },
      "GET /clinic/P1/visit/bookings": { items: [] },
      "GET /clinic/P1/visit/blocks": { items: [] },
      "GET /clinic/P1/visit/settings": { slot_minutes: 15, capacity: 1, horizon_days: 14, min_notice_minutes: 60, expiry_hours: 24, timezone: "Asia/Kolkata" },
      "GET /clinic/P1/visit/availability": { windows: [] },
      "GET /clinic/P1/visit/closures": { days: [] },
      "PUT /clinic/P1/visit/closures": { affected_bookings: 0 },
      "GET /clinic/P1/visit/slots": { slots: [] },
      "GET /clinic/P1/members": { members: [] },
      "GET /clinic/P1/invites": { invites: [] },
      "POST /clinic/P1/invites": { id: "i" },
      "GET /notices": { items: [], unread: 0 },
      "POST /notices/read": { count: 0 },
      "GET /admin/visit/booking-health": { days: 30, clinics: [] },
    });
    const s = { slotMinutes: 15 as const, capacity: 1, horizonDays: 14, minNoticeMinutes: 60, expiryHours: 24, timezone: "Asia/Kolkata" as const };
    await api.getRoles(); await api.listBookings("P1"); await api.confirm("P1", "B1"); await api.decline("P1", "B1"); await api.propose("P1", "B1", "2026-12-01T10:30:00+05:30");
    await api.cancel("P1", "B1"); await api.attendance("P1", "B1", "came"); await api.block("P1", "B1", false); await api.listBlocks("P1");
    await api.getSettings("P1"); await api.putSettings("P1", s); await api.getAvailability("P1"); await api.putAvailability("P1", []);
    await api.getClosures("P1"); await api.setClosure("P1", "2026-12-25", true); await api.getClinicSlots("P1");
    await api.listMembers("P1"); await api.setMemberRole("P1", "U1", "doctor"); await api.removeMember("P1", "U1");
    await api.listInvites("P1"); await api.createInvite("P1", "a@example.com", "staff"); await api.deleteInvite("P1", "I1");
    await api.listNotices(); await api.markNoticesRead(["n"]); await api.markAllNoticesRead();
    await api.adminBookingHealth(); await api.adminAddMember("P1", "a@example.com"); await api.adminSetPlan("P1", { subscriptionTier: "clinic", monthlyPriceInr: 1, subscriptionStatus: "active" });
    const missing = calls
      .map((c) => `${c.method} ${c.path.split("?")[0].replace(/\/(P1|B1|U1|I1|2026-12-25)(?=\/|$)/g, "/{}")}`)
      .filter((k) => !known.has(k));
    expect(missing).toEqual([]);
    expect(calls.length).toBeGreaterThanOrEqual(27);
  });
});
