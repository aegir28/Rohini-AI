import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createHttpPatientApi } from "@/v2/lib/api-http";
import { setTokenGetter } from "@/v2/lib/http";

const REQUEST_ID = ["req", "test", "0001"].join("-");

/** Emergencies, the pause, partial reports and the story that travels with attached files (docs/v2/api-contract.md). */
type Call = { url: string; method: string; body?: Record<string, unknown> };
const calls: Call[] = [];
const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const path = (c: Call) => new URL(c.url).pathname.replace("/api/v1", "");
const record = (url: string, init: RequestInit) => calls.push({ url, method: init.method ?? "GET", body: init.body ? JSON.parse(init.body as string) : undefined });
const REPORT = {
  snapshot_id: "s1", version: 1, case_id: "c1", generated_at: "2026-12-01T09:45:00+00:00",
  summary: [{ id: "n_1", text: "Your records mention a rising value.", flag: "uncertain" }],
  questions_current_doctor: [{ id: "q_1", text: "Could you explain it?" }],
  questions_second_opinion: [{ id: "q_9", text: "Would you recommend a test?" }],
};
const CHAT = { messages: [], remaining: 19, limit: 20 };
class FakeXhr {
  upload = {};
  status = 200;
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;
  open() {}
  send() { queueMicrotask(() => this.onload?.()); }
}

beforeEach(() => {
  calls.length = 0;
  setTokenGetter(async () => "tok");
});
afterEach(() => {
  setTokenGetter(undefined);
  vi.unstubAllGlobals();
});

describe("emergencies and the pause", () => {
  it("passes the server's urgent-help wording through (422 URGENT_HELP_NEEDED) instead of a generic error", async () => {
    const text = "This may be an emergency. Please get urgent medical help now: call 112 or 108 (ambulance).";
    vi.stubGlobal("fetch", vi.fn(async () => ok({ error: { code: "URGENT_HELP_NEEDED", message: text, details: { red_flag: true, category: "cardiac" } } }, 422)));
    await expect(createHttpPatientApi().submitCase({ profileId: "p1", story: "chest pain right now", uploadIds: [], idempotencyKey: REQUEST_ID })).rejects.toMatchObject({ status: 422, code: "URGENT_HELP_NEEDED", message: text });
  });

  it("does not pass any other server message through, and maps 423 to a calm paused message", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ok({ error: { code: "SOMETHING_ELSE", message: "internal detail: stack trace" } }, 500)));
    await expect(createHttpPatientApi().getFollowUp("p1", "c1")).rejects.toMatchObject({ message: "Something went wrong on our side. Please try again." });
    vi.stubGlobal("fetch", vi.fn(async () => ok({ error: { code: "NEW_CASES_PAUSED", message: "paused" } }, 423)));
    await expect(createHttpPatientApi().getFollowUp("p1", "c1")).rejects.toMatchObject({ status: 423, code: "NEW_CASES_PAUSED", message: expect.stringMatching(/paused for a short while/) });
  });
});

describe("the story typed with attached files", () => {
  const stubServer = (concern: () => Response) => {
    vi.stubGlobal("XMLHttpRequest", FakeXhr);
    vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit) => {
      record(url, init);
      const p = new URL(url).pathname.replace("/api/v1", "");
      if (p.endsWith("/documents/upload-url")) return ok({ document_id: "d1", upload_url: "https://storage.example/u" });
      if (p === "/cases" && init.method === "POST") return ok({ id: "c-files", title: "T" }, 201);
      if (p.endsWith("/concern")) return concern();
      return ok({});
    }));
  };
  const file = { name: "a.pdf", size: 10, type: "application/pdf", blob: new Blob(["x"]) };

  it("is sent to the case that already holds the files BEFORE the analysis starts, so the server screens it", async () => {
    stubServer(() => ok({ saved: true }));
    const api = createHttpPatientApi();
    const up = await api.uploadFile("p-files", file, () => {});
    await api.submitCase({ profileId: "p-files", story: "Tired for months", uploadIds: [up.id], idempotencyKey: REQUEST_ID });
    const order = calls.map((c) => `${c.method} ${path(c)}`);
    const concern = order.indexOf("PUT /cases/c-files/concern");
    expect(concern).toBeGreaterThan(-1);
    expect(concern).toBeLessThan(order.indexOf("POST /cases/c-files/analysis"));
    expect(calls[concern].body).toEqual({ concern: "Tired for months" });
  });

  it("stops before the analysis when the server refuses the story as urgent", async () => {
    stubServer(() => ok({ error: { code: "URGENT_HELP_NEEDED", message: "Call 112 or 108." } }, 422));
    const api = createHttpPatientApi();
    const up = await api.uploadFile("p-urgent", file, () => {});
    await expect(api.submitCase({ profileId: "p-urgent", story: "I want to die", uploadIds: [up.id], idempotencyKey: REQUEST_ID })).rejects.toMatchObject({ code: "URGENT_HELP_NEEDED", message: "Call 112 or 108." });
    expect(calls.some((c) => path(c).endsWith("/analysis"))).toBe(false);
  });
});

describe("the partial flag and the line sources", () => {
  it("are decoded from the server instead of being hard-coded", async () => {
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      const p = new URL(url).pathname;
      if (p.endsWith("/report")) return ok({ ...REPORT, partial: true, summary: [{ text: "You mention a fever.", source: "your_information" }, { text: "x", source: "unknown-thing" }] });
      if (p.endsWith("/chat")) return ok(CHAT);
      return ok({ id: "c1", title: "T" });
    }));
    const r = await createHttpPatientApi().getReport("p1", "c1");
    expect(r.partial).toBe(true);
    expect(r.partialNote).toMatch(/could not be read clearly/);
    expect(r.summary.map((l) => l.source)).toEqual(["your_information", null]);
  });

  it("a report without the flag is not partial", async () => {
    vi.stubGlobal("fetch", vi.fn(async (url: string) => (new URL(url).pathname.endsWith("/chat") ? ok(CHAT) : new URL(url).pathname.endsWith("/report") ? ok(REPORT) : ok({ id: "c1", title: "T" }))));
    const r = await createHttpPatientApi().getReport("p1", "c1");
    expect(r.partial).toBe(false);
    expect(r.partialNote).toBeNull();
  });
});
