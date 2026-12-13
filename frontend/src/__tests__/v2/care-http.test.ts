import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createHttpCareApi } from "@/v2/lib/care";
import { setTokenGetter } from "@/v2/lib/http";

/** The live doctors / booking / brief client against the backend's wire contract (docs/v2/api-contract.md §11). */
type Call = { url: URL; method: string; headers: Record<string, string>; body?: Record<string, unknown> };
const calls: Call[] = [];
let answer: unknown = {};
const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

beforeEach(() => {
  calls.length = 0;
  answer = {};
  setTokenGetter(async () => "tok");
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit) => {
      calls.push({ url: new URL(url), method: init.method ?? "GET", headers: init.headers as Record<string, string>, body: init.body ? JSON.parse(init.body as string) : undefined });
      return ok(answer, init.method === "POST" ? 201 : 200);
    }),
  );
});
afterEach(() => {
  setTokenGetter(undefined);
  vi.unstubAllGlobals();
});

describe("doctors near a report", () => {
  it("by location: rounded coordinates, the radius and the active profile; nothing else", async () => {
    answer = { suggested: ["Cardiologist"], run_id: "r1", radius_km: 10, doctors: [{ id: "d", code: "C0001", label: "Heart", kind: "clinic", specialty: "Cardiology", featured: false, distance_km: 2.4, match: "best" }] };
    const r = await createHttpCareApi().doctorsNear("p1", "c 1", { lat: 22.719612345, lng: 75.857712345, radiusKm: 10 });
    const c = calls[0];
    expect(c.url.pathname).toBe("/api/v1/cases/c%201/doctors-nearby");
    expect(Object.fromEntries(c.url.searchParams)).toEqual({ lat: "22.71961", lng: "75.85771", radius_km: "10" });
    expect(c.headers["X-Profile-Id"]).toBe("p1");
    expect(r).toMatchObject({ runId: "r1", radiusKm: 10, city: null });
    expect(r.doctors[0]).toMatchObject({ match: "best", distanceKm: 2.4, city: null, phone: null });
  });

  it("by city: only the city is sent", async () => {
    answer = { suggested: [], city: "Indore", doctors: [] };
    const r = await createHttpCareApi().doctorsNear("p1", "c1", { city: "Indore" });
    expect(Object.fromEntries(calls[0].url.searchParams)).toEqual({ city: "Indore" });
    expect(r).toMatchObject({ city: "Indore", radiusKm: null, runId: null });
  });

  it("the city list", async () => {
    answer = { cities: [{ city: "Indore", partners: 3 }] };
    expect(await createHttpCareApi().cities()).toEqual([{ city: "Indore", partners: 3 }]);
    expect(calls[0].url.pathname).toBe("/api/v1/partners/cities");
  });
});

describe("booking and the clinic", () => {
  it("books with the report only when both ids are given, and always with consent", async () => {
    answer = { id: "a1" };
    const api = createHttpCareApi();
    await api.book({ profileId: "p1", code: "C0001", date: "2026-12-20", slot: "morning", caseId: "c1", runId: "r1" });
    await api.book({ profileId: "p1", code: "C0001", date: "2026-12-20", slot: "evening", caseId: "c1" });
    expect(calls[0].body).toEqual({ code: "C0001", date: "2026-12-20", slot: "morning", consent: true, case_id: "c1", run_id: "r1" });
    expect(calls[1].body).toEqual({ code: "C0001", date: "2026-12-20", slot: "evening", consent: true });
    expect(calls[0].headers["X-Profile-Id"]).toBe("p1");
  });

  it("decides and reads the brief at the documented paths", async () => {
    const api = createHttpCareApi();
    answer = {};
    await api.decide("p 1", "a1", "confirmed", "  Come at 10  ");
    expect(calls[0].url.pathname).toBe("/api/v1/clinic/p%201/appointments/a1/decision");
    expect(calls[0].body).toEqual({ status: "confirmed", reply: "Come at 10" });
    answer = { schema_version: "doctor_brief.v1", patient: "54 y, Male", urgent: false, medicines: ["Aspirin 75 mg 0-1-0"], normal_results_count: 2, caveat: "c", words: 9 };
    const b = await api.brief("p1", "a1");
    expect(calls[1].url.pathname).toBe("/api/v1/clinic/p1/appointments/a1/brief");
    expect(b).toMatchObject({ patient: "54 y, Male", medicines: ["Aspirin 75 mg 0-1-0"], normalResultsCount: 2, problems: [] });
  });
});
