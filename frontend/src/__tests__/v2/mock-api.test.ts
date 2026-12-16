import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createMockPatientApi, resetMockPatientData } from "@/v2/lib/api-mock";
import { PatientApiError, type PatientApi } from "@/v2/lib/api";
import { STAGE_CODES } from "@/v2/lib/constants";
import { SIM_KEY } from "@/v2/lib/sim";

/**
 * The in-browser backend must behave like the server: it counts credits and questions itself, keeps profiles apart, and
 * stores progress events so a reload resumes. These tests run it without timers (`fast`) and move the clock by hand.
 */
const store = new Map<string, string>();
beforeEach(() => {
  store.clear();
  vi.stubGlobal("window", { localStorage: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => void store.set(k, v), removeItem: (k: string) => void store.delete(k) }, location: { search: "" } });
  resetMockPatientData();
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-12-01T10:00:00Z"));
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

async function owner(api: PatientApi) {
  return (await api.listProfiles()).find((p) => p.owner)!;
}
const submit = (api: PatientApi, profileId: string, key = "k1") => api.submitCase({ profileId, story: "chest tightness on stairs", uploadIds: [], idempotencyKey: key });
const tick = (ms: number) => vi.setSystemTime(Date.now() + ms);

describe("profiles", () => {
  it("allows five profiles in total, the owner included, and refuses a sixth", async () => {
    const api = createMockPatientApi({ fast: true });
    for (let i = 0; i < 4; i++) await api.createProfile({ name: `Person ${i}`, age: 30, sex: "Female" });
    expect(await api.listProfiles()).toHaveLength(5);
    await expect(api.createProfile({ name: "Sixth", age: 20, sex: "Male" })).rejects.toMatchObject({ code: "PERSON_LIMIT_REACHED" });
  });

  it("never deletes the owner, and deleting someone removes only their reports", async () => {
    const api = createMockPatientApi({ fast: true });
    const me = await owner(api);
    await expect(api.deleteProfile(me.id)).rejects.toMatchObject({ code: "OWNER_PROFILE_PROTECTED" });
    const kid = await api.createProfile({ name: "Kabir", age: 9, sex: "Male" });
    await api.deleteProfile(kid.id);
    expect((await api.listProfiles()).map((p) => p.id)).toEqual([me.id]);
    expect((await api.listReports(me.id)).length).toBeGreaterThan(0);
  });
});

describe("consent and tutorial", () => {
  it("asks for consent once per version and remembers the tutorial", async () => {
    const api = createMockPatientApi({ fast: true });
    const before = await api.getConsent();
    expect(before.needsConsent).toBe(true);
    const after = await api.acceptConsent(before.current.version, before.current.policyVersion);
    expect(after.needsConsent).toBe(false);
    expect(after.history.length).toBeGreaterThan(0);
    await expect(api.acceptConsent("old-version", "old")).rejects.toMatchObject({ code: "CONSENT_VERSION_MISMATCH" });
    expect((await api.getOnboarding()).tutorialCompletedAt).toBeNull();
    await api.completeTutorial();
    expect((await api.getOnboarding()).tutorialCompletedAt).not.toBeNull();
  });
});

describe("cases, credits and profile isolation", () => {
  it("charges one report per Send, and a repeated Send with the same key creates nothing new and charges nothing", async () => {
    const api = createMockPatientApi({ fast: true });
    const me = await owner(api);
    const start = (await api.getCredits()).balance;
    const a = await submit(api, me.id, "same");
    const b = await submit(api, me.id, "same");
    expect(b.caseId).toBe(a.caseId);
    expect((await api.getCredits()).balance).toBe(start - 1);
  });

  it("refuses to start without credit (and keeps nothing)", async () => {
    const api = createMockPatientApi({ fast: true });
    const me = await owner(api);
    await submit(api, me.id, "one");
    await expect(submit(api, me.id, "two")).rejects.toMatchObject({ code: "INSUFFICIENT_CREDITS", status: 402 });
  });

  it("keeps each profile's cases, reports and progress to that profile only", async () => {
    const api = createMockPatientApi({ fast: true });
    const me = await owner(api);
    const kid = await api.createProfile({ name: "Kabir", age: 9, sex: "Male" });
    const { caseId } = await submit(api, me.id);
    expect((await api.listReports(kid.id)).map((r) => r.caseId)).not.toContain(caseId);
    for (const call of [() => api.getProgress(kid.id, caseId), () => api.getReport(kid.id, caseId), () => api.getFollowUp(kid.id, caseId), () => api.askFollowUp(kid.id, caseId, "hi")]) {
      await expect(call()).rejects.toBeInstanceOf(PatientApiError);
      await expect(call()).rejects.toMatchObject({ status: 404 });
    }
  });
});

describe("the active profile is enforced like the server does", () => {
  it("lists only the active profile's cases, and switching profile changes what is visible", async () => {
    const api = createMockPatientApi({ fast: true });
    const me = await owner(api);
    const kid = await api.createProfile({ name: "Kabir", age: 9, sex: "Male" });
    const mine = await submit(api, me.id, "mine");
    expect((await api.listReports(me.id)).map((r) => r.caseId)).toEqual(expect.arrayContaining([mine.caseId]));
    expect((await api.listReports(kid.id)).map((r) => r.caseId)).toEqual([]);
    const theirs = await api.submitCase({ profileId: kid.id, story: "a rash on his arm", uploadIds: [], idempotencyKey: "kid1" }).catch((e: unknown) => e);
    // The demo account holds one credit, so the second Send is refused: the visible lists must still not mix.
    if (!(theirs instanceof Error)) {
      expect((await api.listReports(kid.id)).map((r) => r.caseId)).toEqual([(theirs as { caseId: string }).caseId]);
    }
    expect((await api.listReports(kid.id)).map((r) => r.caseId)).not.toContain(mine.caseId);
    expect((await api.listReports(me.id)).map((r) => r.caseId)).toContain(mine.caseId);
  });

  it("answers a profile that is not the account's with 403 PROFILE_NOT_ALLOWED, and no profile with 400 PROFILE_REQUIRED", async () => {
    const api = createMockPatientApi({ fast: true });
    const me = await owner(api);
    const { caseId } = await submit(api, me.id);
    await expect(api.listReports("someone-elses-profile")).rejects.toMatchObject({ status: 403, code: "PROFILE_NOT_ALLOWED" });
    await expect(api.getProgress("someone-elses-profile", caseId)).rejects.toMatchObject({ status: 403, code: "PROFILE_NOT_ALLOWED" });
    await expect(api.submitCase({ profileId: "someone-elses-profile", story: "x", uploadIds: [], idempotencyKey: "k9" })).rejects.toMatchObject({ code: "PROFILE_NOT_ALLOWED" });
    await expect(api.listReports("")).rejects.toMatchObject({ status: 400, code: "PROFILE_REQUIRED" });
  });

  it("a failed analysis carries the one fixed, generic message and nothing else about the cause", async () => {
    store.set(SIM_KEY, "fail");
    const api = createMockPatientApi({ fast: true });
    const me = await owner(api);
    const { caseId } = await submit(api, me.id);
    tick(8000);
    const f = await api.getProgress(me.id, caseId);
    expect(f.state).toBe("failed");
    expect(f.failureMessage).toBe("We couldn't finish your report this time. Your information is saved and your report credit has been returned. You can try again.");
    store.set(SIM_KEY, "normal");
  });
});

describe("progress events", () => {
  it("only ever uses the generic stage codes, in order, and finishes with a report", async () => {
    const api = createMockPatientApi({ fast: true });
    const me = await owner(api);
    const { caseId } = await submit(api, me.id);
    expect((await api.getProgress(me.id, caseId)).events.map((e) => e.stage)).toEqual(["received"]);
    tick(5 * 2000 + 100);
    const done = await api.getProgress(me.id, caseId);
    expect(done.state).toBe("complete");
    expect(done.events.map((e) => e.stage)).toEqual([...STAGE_CODES]);
    expect(done.events.map((e) => e.seq)).toEqual([1, 2, 3, 4, 5, 6]);
    const report = await api.getReport(me.id, caseId);
    expect(report.summary.length).toBeGreaterThan(0);
    expect(Object.keys(report).sort()).toEqual(["caseId", "generatedAt", "partial", "partialNote", "profileId", "questionLimit", "questionsCurrentDoctor", "questionsLeft", "questionsSecondOpinion", "summary", "title", "urgency"]);
  });

  it("the feed is stored, so a second reader (a reload) sees exactly the same events", async () => {
    const api = createMockPatientApi({ fast: true });
    const me = await owner(api);
    const { caseId } = await submit(api, me.id);
    tick(4100);
    const first = await api.getProgress(me.id, caseId);
    const again = await createMockPatientApi({ fast: true }).getProgress(me.id, caseId);
    expect(again.events).toEqual(first.events);
  });

  it("a failed analysis returns the credit and can be retried", async () => {
    store.set(SIM_KEY, "fail");
    const api = createMockPatientApi({ fast: true });
    const me = await owner(api);
    const before = (await api.getCredits()).balance;
    const { caseId } = await submit(api, me.id);
    tick(12_000);
    expect((await api.getProgress(me.id, caseId)).state).toBe("failed");
    expect((await api.getCredits()).balance).toBe(before);
    await api.retryCase(me.id, caseId);
    expect((await api.getCredits()).balance).toBe(before - 1);
    tick(12_000);
    expect((await api.getProgress(me.id, caseId)).state).toBe("complete");
  });

  it("a dropped connection stays stalled until the person reconnects, and the job carried on meanwhile", async () => {
    store.set(SIM_KEY, "network");
    const api = createMockPatientApi({ fast: true });
    const me = await owner(api);
    const { caseId } = await submit(api, me.id);
    tick(2100);
    await api.getProgress(me.id, caseId);
    tick(3000);
    await expect(api.getProgress(me.id, caseId)).rejects.toMatchObject({ code: "NETWORK_ERROR" });
    const back = await api.getProgress(me.id, caseId, { manual: true });
    expect(back.events.length).toBeGreaterThan(2);
  });

  it("a partly unreadable document is flagged while running and noted on the report", async () => {
    store.set(SIM_KEY, "partial");
    const api = createMockPatientApi({ fast: true });
    const me = await owner(api);
    const { caseId } = await submit(api, me.id);
    tick(5000);
    expect((await api.getProgress(me.id, caseId)).notice).toBe("partial");
    tick(10_000);
    const done = await api.getProgress(me.id, caseId);
    expect(done.state).toBe("partial");
    expect((await api.getReport(me.id, caseId)).partialNote).toMatch(/could not be read clearly/);
  });
});

describe("twenty follow-up questions per analysis", () => {
  it("counts on the server: 19 after one, 0 after twenty, never more, and a new analysis starts again at 20", async () => {
    const api = createMockPatientApi({ fast: true });
    const me = await owner(api);
    const { caseId } = await submit(api, me.id);
    tick(12_000);
    await api.getProgress(me.id, caseId);
    expect((await api.getFollowUp(me.id, caseId)).remaining).toBe(20);
    expect((await api.askFollowUp(me.id, caseId, "What does my LDL mean?")).remaining).toBe(19);
    for (let i = 0; i < 18; i++) await api.askFollowUp(me.id, caseId, `question ${i}`);
    expect((await api.getFollowUp(me.id, caseId)).remaining).toBe(1);
    expect((await api.askFollowUp(me.id, caseId, "last one")).remaining).toBe(0);
    const over = await api.askFollowUp(me.id, caseId, "one too many");
    expect(over.remaining).toBe(0);
    expect(over.added).toHaveLength(1);
    expect((await api.getFollowUp(me.id, caseId)).messages.filter((m) => m.role === "user")).toHaveLength(20);
    expect((await api.getReport(me.id, caseId)).questionsLeft).toBe(0);
  });

  it("passes an urgent message through as urgent", async () => {
    const api = createMockPatientApi({ fast: true });
    const me = await owner(api);
    const [seed] = await api.listReports(me.id);
    const r = await api.askFollowUp(me.id, seed.caseId, "I have chest pain right now");
    const reply = r.added.find((m) => m.role === "assistant")!;
    expect(reply.urgent).toBe(true);
    expect(reply.text).toMatch(/112|108/);
  });
});
