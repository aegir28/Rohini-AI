// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeEach, describe, expect, it } from "vitest";
import { clearHealthDataOnDevice } from "@/lib/app/clear-local-data";

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
});

describe("clearHealthDataOnDevice", () => {
  it("removes drafts, the last person, seen cases and the pending-consent flag", () => {
    localStorage.setItem("sevoai.draft.case-1", "sample fictional symptom text");
    localStorage.setItem("sevoai.draft.new", "another sample draft");
    localStorage.setItem("sevoai.lastPerson.v1", "person-1");
    localStorage.setItem("sevoai.seenCases.v1", '["c1"]');
    localStorage.setItem("advisorai.mock.v1", "{}");
    localStorage.setItem("advisorai.session.v2", "{}");
    localStorage.setItem("rohini.nearbyAsked.v1", "1");
    sessionStorage.setItem("advisorai.pending-consent", "1");
    sessionStorage.setItem("sevoai.draft.tmp", "text");

    clearHealthDataOnDevice();

    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it("keeps display settings and keys that are not ours", () => {
    localStorage.setItem("sevoai.theme.active", "dark");
    localStorage.setItem("advisorai.prefs.v1", '{"textSize":"large"}');
    localStorage.setItem("sevoai.reportLanguage.v1", "hi");
    localStorage.setItem("unrelated", "x");
    localStorage.setItem("sevoai.draft.x", "text");

    clearHealthDataOnDevice();

    expect(localStorage.getItem("sevoai.theme.active")).toBe("dark");
    expect(localStorage.getItem("advisorai.prefs.v1")).toBe('{"textSize":"large"}');
    expect(localStorage.getItem("sevoai.reportLanguage.v1")).toBe("hi");
    expect(localStorage.getItem("unrelated")).toBe("x");
    expect(localStorage.getItem("sevoai.draft.x")).toBeNull();
  });

  it("does nothing, and does not throw, when there is nothing stored", () => {
    expect(() => clearHealthDataOnDevice()).not.toThrow();
  });
});

describe("where it is called", () => {
  const read = (p: string) => readFileSync(resolve(process.cwd(), p), "utf8");

  it("runs on every sign-out (real and mock), on the SIGNED_OUT event, and when an account is deleted", () => {
    const auth = read("src/v2/auth/auth.tsx");
    expect(auth.match(/clearHealthDataOnDevice\(\)/g)?.length).toBe(3);
    expect(auth).toContain('event === "SIGNED_OUT"');
    // Deleting the account signs out through the same provider, which clears the device.
    const settings = read("src/v2/screens/settings.tsx");
    expect(settings).toMatch(/deleteMyAccount\(\);\s*signOut\(\)/);
  });
});
