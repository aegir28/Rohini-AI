import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createHttpPatientApi } from "@/v2/lib/api-http";
import { setTokenGetter } from "@/v2/lib/http";
import { decodeConsent, decodeOnboarding, decodeProgress } from "@/v2/lib/schemas";

/**
 * The live client, checked against docs/v2/api-contract.md. Every case, report, progress and follow-up request carries
 * the active profile; nothing sensitive is put in a URL; anything the patient app does not know is dropped.
 */
type Call = { url: string; method: string; headers: Record<string, string>; body?: Record<string, unknown> };
const calls: Call[] = [];
const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const REPORT = {
  snapshot_id: "s1", version: 1, case_id: "c1", generated_at: "2026-12-01T09:45:00+00:00",
  summary: [{ id: "n_1", text: "Your records mention a rising value.", flag: "uncertain" }, { text: "A fixed line." }],
  questions_current_doctor: [{ id: "q_1", text: "Could you explain it?" }],
  questions_second_opinion: [{ id: "q_9", text: "Would you recommend a test?" }],
};
const FEED = { state: "in_progress", stage_code: "review", step: 3, total_steps: 6, percent_from_events: 50, events: [{ seq: 1, stage_code: "received", at: "2026-12-01T09:40:00+00:00" }, { seq: 3, stage_code: "review", at: "2026-12-01T09:41:10+00:00" }] };
const CHAT = { messages: [], remaining: 19, limit: 20 };

beforeEach(() => {
  calls.length = 0;
  setTokenGetter(async () => "tok");
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit) => {
    calls.push({ url, method: init.method ?? "GET", headers: init.headers as Record<string, string>, body: init.body ? JSON.parse(init.body as string) : undefined });
    const path = new URL(url).pathname.replace("/api/v1", "");
    if (path.endsWith("/report")) return ok(REPORT);
    if (path.endsWith("/progress")) return ok(FEED);
    if (path.endsWith("/chat")) return ok(init.method === "POST" ? { ...CHAT, messages: [{ id: "m1", role: "user", kind: "question", text: "hi", created_at: "t" }, { id: "m2", role: "assistant", kind: "answer", text: "hello", created_at: "t" }] } : CHAT);
    if (path === "/cases" && init.method === "POST") return ok({ id: "c9", title: "T" }, 201);
    if (path === "/cases") return ok([{ id: "c1", title: "A report", status: "complete", document_count: 2, updated_at: "2026-12-01T00:00:00Z", person_id: "p1" }, { id: "c2", status: "draft", concern: "x", document_count: 1, updated_at: "2026-12-01T00:00:00Z" }]);
    if (/^\/cases\/[^/]+$/.test(path)) return ok({ id: "c1", title: "A report" });
    return ok({});
  }));
});
afterEach(() => {
  setTokenGetter(undefined);
  vi.unstubAllGlobals();
});
const path = (c: Call) => new URL(c.url).pathname.replace("/api/v1", "");

describe("the active profile travels with every request", () => {
  it("sends the profile as a header on each case, report, progress and follow-up call, and as person_id where the contract has it", async () => {
    const api = createHttpPatientApi();
    await api.listReports("p1");
    await api.getProgress("p1", "c1");
    await api.getReport("p1", "c1");
    await api.getFollowUp("p1", "c1");
    await api.askFollowUp("p1", "c1", "hello");
    await api.submitCase({ profileId: "p1", story: "my story", uploadIds: [], idempotencyKey: "key-12345678" });
    expect(calls.length).toBeGreaterThanOrEqual(8);
    for (const c of calls) expect(c.headers["X-Profile-Id"], c.url).toBe("p1");
    expect(calls[0].url).toContain("person_id=p1");
    expect(calls.find((c) => c.method === "POST" && path(c) === "/cases")!.body).toMatchObject({ person_id: "p1" });
  });

  it("does not leak one profile into another: switching the id changes every request", async () => {
    const api = createHttpPatientApi();
    await api.getProgress("p1", "c1");
    await api.getProgress("p2", "c1");
    expect(calls.map((c) => c.headers["X-Profile-Id"])).toEqual(["p1", "p2"]);
    await api.listReports("p2");
    expect(calls[2].url).toContain("person_id=p2");
    expect(calls[2].url).not.toContain("p1");
  });

  it("lists only sent cases (a draft with staged files is not a report) and maps the statuses", async () => {
    const list = await createHttpPatientApi().listReports("p1");
    expect(list.map((r) => [r.caseId, r.status, r.fileCount])).toEqual([["c1", "ready", 2]]);
  });

  it("creates the case with an idempotency key, then starts the analysis with its own, both for the active profile", async () => {
    const out = await createHttpPatientApi().submitCase({ profileId: "p1", story: "my story", uploadIds: [], idempotencyKey: "abcdefgh1234" });
    expect(out.caseId).toBe("c9");
    const [create, run] = calls;
    expect(create.method).toBe("POST");
    expect(path(create)).toBe("/cases");
    expect(create.headers["Idempotency-Key"]).toBe("case-abcdefgh1234");
    expect(create.body).toMatchObject({ concern: "my story", person_id: "p1" });
    expect(path(run)).toBe("/cases/c9/analysis");
    expect(run.headers["Idempotency-Key"]).toBe("run-abcdefgh1234");
    // the contract: 8 to 128 characters of A-Za-z0-9_.:-
    for (const c of [create, run]) expect(c.headers["Idempotency-Key"]).toMatch(/^[A-Za-z0-9_.:-]{8,128}$/);
  });

  it("keeps the access token in a header, never in the address", async () => {
    await createHttpPatientApi().getProgress("p1", "c1");
    expect(calls[0].headers.Authorization).toBe("Bearer tok");
    expect(calls[0].url).not.toContain("tok");
  });

  it("asks and reads the follow-up chat on the case, at most 500 characters", async () => {
    const r = await createHttpPatientApi().askFollowUp("p1", "c1", "x".repeat(600));
    expect(calls[0].method).toBe("POST");
    expect(path(calls[0])).toBe("/cases/c1/chat");
    expect((calls[0].body!.message as string).length).toBe(500);
    expect(r.remaining).toBe(19);
    expect(r.limit).toBe(20);
  });
});

describe("consent and tutorial follow the contract", () => {
  it("reads GET /consent/status and posts the current version and policy version", async () => {
    vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit) => {
      calls.push({ url, method: init.method ?? "GET", headers: init.headers as Record<string, string>, body: init.body ? JSON.parse(init.body as string) : undefined });
      return ok({ scope: "account", current_version: "2026-12-v1", current_policy_version: "2026-12-v1", accepted: false, requires_consent: true });
    }));
    const api = createHttpPatientApi();
    const s = await api.getConsent();
    expect(path(calls[0])).toBe("/consent/status");
    expect(s.needsConsent).toBe(true);
    await api.acceptConsent(s.current.version, s.current.policyVersion);
    expect(path(calls[1])).toBe("/consent");
    expect(calls[1].body).toEqual({ version: "2026-12-v1", policy_version: "2026-12-v1", scope: "account" });
  });

  it("asks again only when the server says consent is required", () => {
    const base = { current_version: "v2", current_policy_version: "v2" };
    expect(decodeConsent({ ...base, accepted: true, accepted_version: "v2", accepted_policy_version: "v2", accepted_at: "t", requires_consent: false }).needsConsent).toBe(false);
    expect(decodeConsent({ ...base, accepted: false, accepted_version: "v1", accepted_at: "t", requires_consent: true }).needsConsent).toBe(true);
    expect(decodeConsent({ ...base, accepted: false, requires_consent: true }).history).toEqual([]);
  });

  it("reads and completes the tutorial through /onboarding/tutorial", async () => {
    expect(decodeOnboarding({ completed: false }).tutorialCompletedAt).toBeNull();
    expect(decodeOnboarding({ completed: true, completed_at: "2026-12-01T09:31:00+00:00" }).tutorialCompletedAt).toBe("2026-12-01T09:31:00+00:00");
    vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit) => {
      calls.push({ url, method: init.method ?? "GET", headers: init.headers as Record<string, string>, body: init.body ? JSON.parse(init.body as string) : undefined });
      return ok({ completed: true, completed_at: "2026-12-01T09:31:00+00:00" });
    }));
    expect((await createHttpPatientApi().completeTutorial()).tutorialCompletedAt).not.toBeNull();
    expect(calls[0].method).toBe("POST");
    expect(path(calls[0])).toBe("/onboarding/tutorial");
    expect(calls[0].body).toEqual({ action: "complete" });
  });
});

describe("what comes back", () => {
  it("builds the report from the contract: a summary and two lists of questions, with the allowance from the chat", async () => {
    const r = await createHttpPatientApi().getReport("p1", "c1");
    expect(r.summary).toEqual([{ text: "Your records mention a rising value.", flag: "uncertain", source: null }, { text: "A fixed line.", flag: null, source: null }]);
    expect(r.partial).toBe(false);
    expect(r.partialNote).toBeNull();
    expect(r.questionsCurrentDoctor).toEqual(["Could you explain it?"]);
    expect(r.questionsSecondOpinion).toEqual(["Would you recommend a test?"]);
    expect(r.questionsLeft).toBe(19);
    expect(r.questionLimit).toBe(20);
    expect(r.title).toBe("A report");
    expect(Object.keys(r).sort()).toEqual(["caseId", "generatedAt", "partial", "partialNote", "profileId", "questionLimit", "questionsCurrentDoctor", "questionsLeft", "questionsSecondOpinion", "summary", "title", "urgency"]);
  });

  it("drops any field the patient app does not know, so an internal one can never reach a screen", async () => {
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      const p = new URL(url).pathname;
      if (p.endsWith("/report")) return ok({ ...REPORT, perspectives: [{ specialist: "cardiology" }], model: "x", differences: [1], run_stages: [1], summary: [{ text: "ok", flag: "disagreement", agent: "a" }] });
      if (p.endsWith("/chat")) return ok(CHAT);
      return ok({ id: "c1", title: "T" });
    }));
    const r = await createHttpPatientApi().getReport("p1", "c1");
    expect(JSON.stringify(r)).not.toMatch(/perspective|specialist|cardiology|model|difference|run_stage|agent|disagreement/);
    expect(r.summary[0].flag).toBe("uncertain");
  });

  it("maps the progress feed: ready is complete, failed is failed, and `failed` never counts as a stage", () => {
    const running = decodeProgress(FEED, "c1");
    expect(running.state).toBe("running");
    expect(running.percent).toBe(50);
    expect(running.events.map((e) => e.stage)).toEqual(["received", "review"]);
    expect(decodeProgress({ state: "ready", percent_from_events: 100, events: [] }, "c1").state).toBe("complete");
    const failed = decodeProgress({ state: "failed", stage_code: "failed", events: [{ seq: 1, stage_code: "received", at: "t" }, { seq: 2, stage_code: "failed", at: "t" }] }, "c1");
    expect(failed.state).toBe("failed");
    expect(failed.events.map((e) => e.stage)).toEqual(["received"]);
    expect(decodeProgress({ state: "not_started" }, "c1").events).toEqual([]);
  });

  it("passes the server's fixed failure sentence only for a failed run", () => {
    const msg = "We couldn't finish your report this time. Your information is saved and your report credit has been returned. You can try again.";
    expect(decodeProgress({ state: "failed", stage_code: "failed", failure_message: msg, events: [] }, "c1").failureMessage).toBe(msg);
    expect(decodeProgress({ state: "failed", events: [] }, "c1").failureMessage).toBeNull();
    expect(decodeProgress({ ...FEED, failure_message: msg }, "c1").failureMessage).toBeNull();
  });

  it("keeps the server's profile error codes so a screen can tell 'not your profile' from 'not found'", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ error: { code: "PROFILE_NOT_ALLOWED", message: "That profile cannot be used." } }), { status: 403 })));
    await expect(createHttpPatientApi().getProgress("p1", "c1")).rejects.toMatchObject({ status: 403, code: "PROFILE_NOT_ALLOWED" });
  });

  it("does not send a profile on account-level calls (consent, credits, people, data export)", async () => {
    const api = createHttpPatientApi();
    await api.getConsent().catch(() => undefined);
    await api.getCredits().catch(() => undefined);
    await api.listProfiles().catch(() => undefined);
    await api.exportMyData().catch(() => undefined);
    expect(calls.length).toBe(4);
    for (const c of calls) expect(c.headers["X-Profile-Id"], c.url).toBeUndefined();
  });

  it("ignores a stage code it does not know instead of showing it", () => {
    const f = decodeProgress({ ...FEED, events: [{ seq: 1, stage_code: "cardiology_pass", at: "t" }, { seq: 2, stage_code: "history", at: "t" }] }, "c1");
    expect(f.events.map((e) => e.stage)).toEqual(["history"]);
  });

  it("turns a failure into a safe message and code, never the server's own text", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ error: { code: "INSUFFICIENT_CREDITS", message: "internal: model vertex quota" } }), { status: 402 })));
    await expect(createHttpPatientApi().submitCase({ profileId: "p1", story: "s", uploadIds: [], idempotencyKey: "k-12345678" })).rejects.toMatchObject({ code: "INSUFFICIENT_CREDITS", message: "You are out of reports." });
    vi.stubGlobal("fetch", vi.fn(async () => new Response("boom", { status: 500 })));
    await expect(createHttpPatientApi().getProgress("p1", "c1")).rejects.toMatchObject({ code: "SERVER_ERROR" });
    vi.stubGlobal("fetch", vi.fn(async () => { throw new Error("socket hang up to vertex.googleapis.com"); }));
    const e = await createHttpPatientApi().getProgress("p1", "c1").catch((x: Error) => x);
    expect((e as Error).message).not.toMatch(/vertex|googleapis|socket/);
  });
});
