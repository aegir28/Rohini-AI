// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from "vitest";
import { decodeClinicList, decodeClinicStats, decodeInbox } from "@/lib/api/http/clinic";
import { CLINIC } from "@/i18n/clinic-text";

type MockApi = typeof import("@/mocks/mock-api").mockApi;
let mockApi: MockApi;

beforeEach(async () => {
  localStorage.clear();
  vi.resetModules();
  ({ mockApi } = await import("@/mocks/mock-api"));
});

describe("clinic workspace (mock)", () => {
  it("looks up the demo clinic by its code, and rejects anything else the same way", async () => {
    await expect(mockApi.lookupClinic("democlinic")).resolves.toMatchObject({ label: "Demo Clinic" });
    await expect(mockApi.lookupClinic("NOSUCH1")).rejects.toThrow("NOT_FOUND");
  });

  it("a sent case lands in the inbox once, even if sent twice", async () => {
    const before = (await mockApi.getClinicInbox("clinic-demo")).length;
    await mockApi.sendCaseToClinic("DEMOCLINIC", "case-1", "run-9");
    await mockApi.sendCaseToClinic("DEMOCLINIC", "case-1", "run-9");
    const inbox = await mockApi.getClinicInbox("clinic-demo");
    expect(inbox).toHaveLength(before + 1);
    expect(inbox[0]).toMatchObject({ opened: false });
  });

  it("a label the patient typed arrives with the case; none typed means none stored", async () => {
    await mockApi.sendCaseToClinic("DEMOCLINIC", "case-1", "run-A", "  Ravi, ends 4455 ");
    await mockApi.sendCaseToClinic("DEMOCLINIC", "case-1", "run-B");
    const inbox = await mockApi.getClinicInbox("clinic-demo");
    expect(inbox.find((i) => i.id === "inbox-run-A")?.patientLabel).toBe("Ravi, ends 4455");
    expect(inbox.find((i) => i.id === "inbox-run-B")?.patientLabel).toBeUndefined();
  });

  it("opening a case marks it opened and the estimate follows (two minutes per opened case)", async () => {
    const before = await mockApi.getClinicStats("clinic-demo");
    const [first] = (await mockApi.getClinicInbox("clinic-demo")).filter((i) => !i.opened);
    await mockApi.openClinicInboxCase("clinic-demo", first!.id);
    const after = await mockApi.getClinicStats("clinic-demo");
    expect(after.opened).toBe(before.opened + 1);
    expect(after.estimatedMinutesSaved).toBe(after.opened * 2);
  });

  it("refuses a clinic you are not a member of", async () => {
    await expect(mockApi.getClinicInbox("someone-elses")).rejects.toThrow("NOT_FOUND");
    await expect(mockApi.getClinicStats("someone-elses")).rejects.toThrow("NOT_FOUND");
  });
});

describe("clinic wire decode", () => {
  it("decodes a clinic on its trial, with nothing priced", () => {
    expect(
      decodeClinicList({
        clinics: [{ id: "c1", code: "CLINICA1", label: "City Clinic", kind: "clinic", subscription_status: "trial", trial_days_left: 23, accepting: true }],
      }),
    ).toEqual([
      {
        id: "c1", code: "CLINICA1", label: "City Clinic", kind: "clinic", subscriptionTier: undefined,
        subscriptionStatus: "trial", monthlyPriceInr: undefined, trialEndsAt: undefined, trialDaysLeft: 23, accepting: true,
      },
    ]);
  });

  it("decodes the stats and the inbox", () => {
    expect(
      decodeClinicStats({
        received: 1, opened: 1, estimated_minutes_saved: 2, nearby_viewed: 0, nearby_called: 0, nearby_directions: 0, nearby_booked: 0,
      }),
    ).toMatchObject({ estimatedMinutesSaved: 2 });
    expect(decodeInbox({ items: [{ id: "i", received_at: "2026-01-01T00:00:00Z", opened: false }] })).toEqual([
      { id: "i", receivedAt: "2026-01-01T00:00:00Z", opened: false, lastOpenedAt: undefined },
    ]);
  });

  it("rejects a field the contract does not name", () => {
    expect(() => decodeInbox({ items: [{ id: "i", received_at: "x", opened: false, patient_name: "A" }] })).toThrow();
  });
});

describe("the words", () => {
  it("every line exists in all three languages", () => {
    for (const [key, entry] of Object.entries(CLINIC)) {
      expect(entry.en, key).toBeTruthy();
      expect(entry.hi, key).toBeTruthy();
      expect(entry.hinglish, key).toBeTruthy();
    }
  });
});
