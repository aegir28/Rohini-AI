import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it, vi } from "vitest";
import { bookDoctorHref } from "@/components/report/book-doctor-button";
import { ApiError } from "@/lib/api/http/client";
import type { HttpClient } from "@/lib/api/http/client";
import {
  BookingItemWireSchema,
  NoticeItemWireSchema,
  ShareItemWireSchema,
  ShareRevokedWireSchema,
  SlotListWireSchema,
  decodeBookings,
  decodeNotices,
  encodeBookingInput,
} from "@/lib/api/http/visit-patient";
import { createHttpVisitPatientApi } from "@/lib/api/visit-patient";
import { VISIT_CONSENT_VERSION, visitFlowEnabled } from "@/lib/visit-flow";
import { CITIES, VISIT_PATIENT, tvp } from "@/i18n/visit-patient-text";

describe("the flag", () => {
  it("is off unless exactly true or 1, so the old flow is the default", () => {
    expect(visitFlowEnabled(undefined)).toBe(false);
    expect(visitFlowEnabled("")).toBe(false);
    expect(visitFlowEnabled("false")).toBe(false);
    expect(visitFlowEnabled("yes")).toBe(false);
    expect(visitFlowEnabled("true")).toBe(true);
    expect(visitFlowEnabled("1")).toBe(true);
  });
  it("re-points the one Book href only when on; off keeps the old nearby flow", () => {
    expect(bookDoctorHref("c 1", "r/1", false)).toBe("/nearby/?case=c%201&run=r%2F1");
    expect(bookDoctorHref("c1", undefined, false)).toBe("/nearby/");
    expect(bookDoctorHref("c 1", "r/1", true)).toBe("/book/?case=c%201&run=r%2F1");
    expect(bookDoctorHref("c1", null, true)).toBe("/book/");
  });
  it("uses the consent version the server accepts", () => {
    const py = readFileSync(fileURLToPath(new URL("../../../../backend/app/schemas/visit.py", import.meta.url)), "utf8");
    expect(py).toContain(`CONSENT_VERSION = "${VISIT_CONSENT_VERSION}"`);
  });
});

function fake(responses: Record<string, unknown>) {
  const calls: { method: string; path: string; body?: unknown }[] = [];
  const client: HttpClient = {
    request: vi.fn(async (method: string, path: string, o?: { body?: unknown }) => {
      calls.push({ method, path, body: o?.body });
      const r = responses[`${method} ${path}`];
      if (r instanceof Error) throw r;
      return r;
    }),
    requestBlob: vi.fn(),
  };
  return { client, calls };
}

const BOOKING = { id: "b1", clinic_label: "City Clinic", slot_start: "2026-12-01T05:00:00+00:00", slot_end: "2026-12-01T05:15:00+00:00", status: "requested", expires_at: "2026-12-02T05:00:00+00:00", share_brief: true, share_contact: false, share_active: true, created_at: "2026-11-30" };

describe("the HTTP client for the patient API", () => {
  it("calls the documented routes and decodes snake_case to camelCase", async () => {
    const { client, calls } = fake({
      "GET /visit/slots?code=CLINICA1&days=14": { timezone: "Asia/Kolkata", slots: [{ start: "2026-12-01T04:30:00+00:00", end: "2026-12-01T04:45:00+00:00" }] },
      "GET /visit/bookings": { items: [{ ...BOOKING, clinic_phone: "+919800011122", requested_start: "2026-12-01T04:00:00+00:00" }] },
      "POST /visit/bookings": { id: "b1" },
      "GET /visit/shares": { items: [{ link_id: "l1", clinic_label: "City Clinic", booking_id: "b1", booking_status: "confirmed", created_at: "2026-11-30", expires_at: "2026-12-30T00:00:00+00:00", active: true, view_count: 2, last_viewed_at: "2026-12-01T00:00:00+00:00" }] },
      "POST /visit/shares/l%2F1/revoke": { revoked: true, booking_cancelled: true, booking_id: "b1" },
      "GET /notices/unread-count?audience=patient": { count: 3 },
    });
    const api = createHttpVisitPatientApi(client);
    expect(await api.getSlots("CLINICA1")).toEqual([{ start: "2026-12-01T04:30:00+00:00", end: "2026-12-01T04:45:00+00:00" }]);
    const [b] = await api.listBookings();
    expect(b).toMatchObject({ id: "b1", clinicLabel: "City Clinic", clinicPhone: "+919800011122", requestedStart: "2026-12-01T04:00:00+00:00", shareBrief: true });
    expect(await api.listShares()).toEqual([{ linkId: "l1", clinicLabel: "City Clinic", bookingId: "b1", bookingStatus: "confirmed", createdAt: "2026-11-30", expiresAt: "2026-12-30T00:00:00+00:00", revokedAt: undefined, active: true, viewCount: 2, lastViewedAt: "2026-12-01T00:00:00+00:00" }]);
    expect(await api.revokeShare("l/1")).toEqual({ bookingCancelled: true, bookingId: "b1" });
    expect(await api.unreadCount()).toBe(3);
    await api.cancelBooking("b1");
    await api.respondToProposal("b1", true);
    await api.markRead(["n1"]);
    await api.markRead([]);
    await api.markAllRead();
    expect(calls.map((c) => `${c.method} ${c.path}`)).toEqual([
      "GET /visit/slots?code=CLINICA1&days=14",
      "GET /visit/bookings",
      "GET /visit/shares",
      "POST /visit/shares/l%2F1/revoke",
      "GET /notices/unread-count?audience=patient",
      "POST /visit/bookings/b1/cancel",
      "POST /visit/bookings/b1/respond",
      "POST /notices/read",
      "POST /notices/read-all?audience=patient",
    ]);
    expect(calls.find((c) => c.path.endsWith("/respond"))!.body).toEqual({ accept: true });
    expect(calls.find((c) => c.path === "/notices/read")!.body).toEqual({ ids: ["n1"] });
  });

  it("asks for the patient's notices only", async () => {
    const { client, calls } = fake({ "GET /notices?audience=patient&unread_only=false&limit=30": { items: [], unread: 0 } });
    await createHttpVisitPatientApi(client).listNotices();
    expect(calls[0]!.path).toBe("/notices?audience=patient&unread_only=false&limit=30");
  });

  it("reads the doctor brief from /cases/{id}/doctor-brief and treats 404 as no brief", async () => {
    const brief = { reason: [], medicines: [], conditions: [], allergies: [], allergies_none_known: true, results: [], done: [], pending: [], questions: ["Q"] };
    const ok = createHttpVisitPatientApi(fake({ "GET /cases/c1/doctor-brief": brief }).client);
    expect((await ok.getDoctorBrief("c1"))?.questions).toEqual(["Q"]);
    const missing = createHttpVisitPatientApi(fake({ "GET /cases/c1/doctor-brief": new ApiError(404, "RUN_NOT_FOUND", "x", "r") }).client);
    expect(await missing.getDoctorBrief("c1")).toBeNull();
    const broken = createHttpVisitPatientApi(fake({ "GET /cases/c1/doctor-brief": new ApiError(500, "INTERNAL", "x", "r") }).client);
    await expect(broken.getDoctorBrief("c1")).rejects.toBeInstanceOf(ApiError);
  });

  it("builds the booking body exactly as documented: absent optionals, never null, case ids only as a pair", () => {
    const base = { code: "CLINICA1", slotStart: "2026-12-01T10:30:00+05:30", consentVersion: "vf2.1", share: { brief: false, contact: false, days: 30 }, patient: { name: "Asha K", age: 41, sex: "female" as const, bookedFor: "self" as const } };
    const body = encodeBookingInput(base);
    expect(body).toEqual({ code: "CLINICA1", slot_start: "2026-12-01T10:30:00+05:30", consent: true, consent_version: "vf2.1", share: { brief: false, contact: false, days: 30 }, patient: { name: "Asha K", age: 41, sex: "female", booked_for: "self" } });
    expect(JSON.stringify(body)).not.toContain("null");
    expect(encodeBookingInput({ ...base, caseId: "c" })).not.toHaveProperty("case_id");
    const full = encodeBookingInput({ ...base, caseId: "c", runId: "r", patient: { ...base.patient, contact: "+91 98000 11166" } });
    expect(full).toMatchObject({ case_id: "c", run_id: "r" });
    expect((full.patient as Record<string, unknown>).contact).toBe("+91 98000 11166");
  });

  it("refuses an unknown key or an explicit null from the server (strict, absent never null)", () => {
    expect(() => decodeBookings({ items: [{ ...BOOKING, surprise: 1 }] })).toThrow();
    expect(() => decodeBookings({ items: [{ ...BOOKING, reply: null }] })).toThrow();
    expect(decodeBookings({ items: [BOOKING] })[0]!.reply).toBeUndefined();
    expect(() => decodeNotices({ items: [], unread: -1 })).toThrow();
  });
});

/** Wire parity: the keys of each strict wire schema equal the fields of the backend's Pydantic model. */
const PY = readFileSync(fileURLToPath(new URL("../../../../backend/app/schemas/visit.py", import.meta.url)), "utf8");
function pyFields(cls: string): string[] {
  const start = PY.indexOf(`class ${cls}(`);
  expect(start, `class ${cls} in visit.py`).toBeGreaterThan(-1);
  const rest = PY.slice(start).split("\n").slice(1);
  const out: string[] = [];
  for (const line of rest) {
    if (/^class |^# ──/.test(line)) break;
    const m = /^    ([a-z_]+):/.exec(line);
    if (m) out.push(m[1]!);
  }
  return out;
}
const keys = (schema: { shape: Record<string, unknown> }) => Object.keys(schema.shape).sort();

describe("wire parity with backend/app/schemas/visit.py", () => {
  it("slots, bookings, shares, revoke and notices have the same keys as the server models", () => {
    expect(keys(SlotListWireSchema)).toEqual(pyFields("SlotList").sort());
    expect(keys(BookingItemWireSchema)).toEqual(pyFields("BookingItem").sort());
    expect(keys(ShareItemWireSchema)).toEqual(pyFields("ShareItem").sort());
    expect(keys(ShareRevokedWireSchema)).toEqual(pyFields("ShareRevoked").sort());
    expect(keys(NoticeItemWireSchema)).toEqual(pyFields("NoticeItem").sort());
  });
  it("the booking body keys equal CreateBooking, ShareChoice and PatientDetails", () => {
    const body = encodeBookingInput({ code: "A", slotStart: "s", consentVersion: "v", share: { brief: true, contact: true, days: 1 }, patient: { name: "n", age: 1, sex: "male", bookedFor: "self", contact: "+911234567" }, caseId: "c", runId: "r" });
    expect(Object.keys(body).sort()).toEqual(pyFields("CreateBooking").sort());
    expect(Object.keys(body.share as object).sort()).toEqual(pyFields("ShareChoice").sort());
    expect(Object.keys(body.patient as object).sort()).toEqual(pyFields("PatientDetails").sort());
  });
  it("status and notice type lists equal the server's", () => {
    const lit = (name: string) => [...new RegExp(`${name} = Literal\\[([^\\]]+)\\]`).exec(PY)![1]!.matchAll(/"([a-z_]+)"/g)].map((m) => m[1]!).sort();
    const statuses = (BookingItemWireSchema.shape.status.options as string[]).slice().sort();
    expect(statuses).toEqual(lit("VisitStatus"));
    const types = (NoticeItemWireSchema.shape.type.options as string[]).slice().sort();
    expect(types).toEqual(lit("NoticeType"));
  });
  it("every route used exists in the API-surface snapshot", () => {
    const surface = JSON.parse(readFileSync(fileURLToPath(new URL("../../../../backend/tests/fixtures/api-surface.json", import.meta.url)), "utf8")) as { paths: Record<string, string[]> };
    const used: [string, string][] = [
      ["/api/v1/visit/slots", "get"],
      ["/api/v1/visit/bookings", "post"],
      ["/api/v1/visit/bookings", "get"],
      ["/api/v1/visit/bookings/{booking_id}/cancel", "post"],
      ["/api/v1/visit/bookings/{booking_id}/respond", "post"],
      ["/api/v1/visit/shares", "get"],
      ["/api/v1/visit/shares/{link_id}/revoke", "post"],
      ["/api/v1/notices", "get"],
      ["/api/v1/notices/unread-count", "get"],
      ["/api/v1/notices/read", "post"],
      ["/api/v1/notices/read-all", "post"],
      ["/api/v1/cases/{case_id}/doctor-brief", "get"],
    ];
    for (const [path, verb] of used) expect(surface.paths[path], path).toContain(verb);
  });
});

describe("the words", () => {
  const DEVANAGARI = /[ऀ-ॿ]/;
  const vars = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]!).sort();

  it("every entry has English, Hindi in Devanagari and Hinglish", () => {
    for (const [k, v] of Object.entries(VISIT_PATIENT)) {
      expect(v.en.trim(), k).not.toBe("");
      expect(v.hinglish.trim(), k).not.toBe("");
      expect(DEVANAGARI.test(v.hi), `${k} Hindi must be Devanagari`).toBe(true);
      expect(DEVANAGARI.test(v.hinglish), `${k} Hinglish must be Latin letters`).toBe(false);
    }
  });
  it("English, Hindi and Hinglish carry the same {placeholders}", () => {
    for (const [k, v] of Object.entries(VISIT_PATIENT)) {
      expect(vars(v.hi), `${k} hi`).toEqual(vars(v.en));
      expect(vars(v.hinglish), `${k} hinglish`).toEqual(vars(v.en));
    }
  });
  it("never says Rohini AI is a doctor, and never mentions WhatsApp, payment, ranking, featured or source links", () => {
    const all = Object.values(VISIT_PATIENT).flatMap((v) => [v.en, v.hinglish]).join("\n");
    expect(all).not.toMatch(/whatsapp|featured|sponsor|rating|stars|pay now|price|₹|source link/i);
    expect(all).not.toMatch(/Rohini AI (is|will be) (a|your) doctor/i);
    expect(all).not.toMatch(/diagnos(e|is) you|we (diagnose|prescribe)|prescrib(e|ing) (for )?you/i);
    for (const v of Object.values(VISIT_PATIENT)) expect(v.hi).not.toMatch(/WhatsApp|व्हाट्सएप/i);
    expect(tvp("consent.notDoctor", {}, "en")).toBe("Rohini AI is not a doctor. It does not diagnose or advise treatment.");
  });
  it("has every key the screens use, and interpolates", () => {
    expect(tvp("consent.age", { age: 7 }, "hi")).toBe("7 साल");
    expect(tvp("sh.stopAsk", { clinic: "City Clinic" }, "hinglish")).toContain("City Clinic");
    expect(tvp("no.such.key", {}, "hi")).toBe("no.such.key");
  });
  it("cities have Hindi names and are real coordinates in India", () => {
    for (const c of CITIES) {
      expect(DEVANAGARI.test(c.hi)).toBe(true);
      expect(c.lat).toBeGreaterThan(8);
      expect(c.lat).toBeLessThan(37);
      expect(c.lng).toBeGreaterThan(68);
      expect(c.lng).toBeLessThan(98);
    }
  });
  it("every tvp key used in the visit screens exists", () => {
    const dir = fileURLToPath(new URL("../../", import.meta.url));
    const files = ["components/visit/book-flow.tsx", "components/visit/booking-card.tsx", "components/visit/consent-card.tsx", "components/visit/notices.tsx", "components/visit/my-bookings.tsx", "components/visit/shared-with-doctors.tsx", "components/visit/slot-picker.tsx", "features/visit/time.ts", "app/(app)/book/page.tsx", "app/(app)/notices/page.tsx", "app/(app)/profile/shares/page.tsx", "app/(app)/appointments/page.tsx"];
    for (const f of files) {
      const src = readFileSync(`${dir}${f}`, "utf8");
      for (const m of src.matchAll(/tvp\(\s*"([^"]+)"/g)) expect(VISIT_PATIENT[m[1]!], `${f}: ${m[1]}`).toBeTruthy();
    }
  });
});
