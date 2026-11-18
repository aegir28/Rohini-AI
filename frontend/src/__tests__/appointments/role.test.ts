import { describe, expect, it } from "vitest";
import { availableModes, needsChoice, pickMode } from "@/features/role/role";

const facts = (over: Partial<{ clinicCount: number; hasApplication: boolean; isAdmin: boolean }> = {}) => ({
  clinicCount: 0, hasApplication: false, isAdmin: false, ...over,
});

describe("roles", () => {
  it("everyone is a patient; the other views come from the account itself", () => {
    expect(availableModes(facts())).toEqual(["patient"]);
    expect(availableModes(facts({ clinicCount: 1 }))).toEqual(["patient", "partner"]);
    expect(availableModes(facts({ hasApplication: true }))).toEqual(["patient", "partner"]); // an applicant has a clinic view too
    expect(availableModes(facts({ isAdmin: true }))).toEqual(["patient", "admin"]);
    expect(availableModes(facts({ clinicCount: 2, isAdmin: true }))).toEqual(["patient", "partner", "admin"]);
  });

  it("a clinic member lands in their clinic, everyone else as a patient", () => {
    expect(pickMode(["patient", "partner"], null, facts({ clinicCount: 1 }))).toBe("partner");
    expect(pickMode(["patient"], null, facts())).toBe("patient");
    expect(pickMode(["patient", "admin"], null, facts({ isAdmin: true }))).toBe("patient"); // the owner opens as a patient unless they chose otherwise
  });

  it("remembers the last view the person used, when it is still available", () => {
    expect(pickMode(["patient", "partner"], "patient", facts({ clinicCount: 1 }))).toBe("patient");
    expect(pickMode(["patient", "partner", "admin"], "admin", facts({ clinicCount: 1, isAdmin: true }))).toBe("admin");
  });

  it("never shows the owner view to an account that is not the owner", () => {
    expect(pickMode(["patient"], "admin", facts())).toBe("patient");
  });

  it("keeps someone who said they are a clinic in the clinic view, where they register, before any application exists", () => {
    expect(pickMode(["patient"], "partner", facts())).toBe("partner");
    expect(needsChoice(["patient"], "partner")).toBe(false); // the question is asked once
  });

  it("asks a brand-new account how it will use the app, once, and nobody else", () => {
    expect(needsChoice(["patient"], null)).toBe(true);
    expect(needsChoice(["patient"], "patient")).toBe(false);
    expect(needsChoice(["patient", "partner"], null)).toBe(false);
    expect(needsChoice(["patient", "admin"], null)).toBe(false);
  });
});
