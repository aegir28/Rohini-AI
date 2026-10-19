import { describe, expect, it } from "vitest";
import type { Person } from "@/domain/types";
import { PROFILE, tp } from "@/i18n/profile-text";
import {
  detailsFromPerson,
  detailsLine,
  detailsProblem,
  detailsToPatch,
  EMPTY_DETAILS,
  isComplete,
  needsMonths,
  needsPregnancy,
  parseYears,
  sexToWire,
} from "@/lib/profile/details";

const base: Person = { id: "p", displayName: "Me", relation: "self", isSelf: true, createdAt: "2026-10-01T00:00:00Z" };
const d = (over: Partial<typeof EMPTY_DETAILS>) => ({ ...EMPTY_DETAILS, ...over });

describe("the details everyone is asked once", () => {
  it("asks months only under 2 years", () => {
    expect(needsMonths(d({ years: "1" }))).toBe(true);
    expect(needsMonths(d({ years: "0" }))).toBe(true);
    expect(needsMonths(d({ years: "2" }))).toBe(false);
    expect(needsMonths(d({ years: "" }))).toBe(false);
  });

  it("asks about pregnancy only of a woman or girl aged 12 to 55", () => {
    expect(needsPregnancy(d({ years: "30", sex: "F" }))).toBe(true);
    expect(needsPregnancy(d({ years: "12", sex: "F" }))).toBe(true);
    expect(needsPregnancy(d({ years: "55", sex: "F" }))).toBe(true);
    expect(needsPregnancy(d({ years: "11", sex: "F" }))).toBe(false);
    expect(needsPregnancy(d({ years: "56", sex: "F" }))).toBe(false);
    for (const sex of ["M", "other", "none"] as const) expect(needsPregnancy(d({ years: "30", sex }))).toBe(false);
  });

  it("accepts whole years from 0 to 120 and nothing else", () => {
    expect(parseYears("0")).toBe(0);
    expect(parseYears("120")).toBe(120);
    for (const bad of ["", "121", "-1", "4.5", "forty", "1e1"]) expect(parseYears(bad)).toBeNull();
  });

  it("needs an age and a sex, and keeps months within 0 to 11", () => {
    expect(detailsProblem(EMPTY_DETAILS)).toBe("age");
    expect(detailsProblem(d({ years: "30" }))).toBe("sex");
    expect(detailsProblem(d({ years: "30", sex: "M" }))).toBeNull();
    expect(detailsProblem(d({ years: "1", months: "12", sex: "M" }))).toBe("months");
    expect(detailsProblem(d({ years: "1", months: "", sex: "M" }))).toBeNull();
  });

  it("keeps Other and Prefer not to say as the server's X", () => {
    expect([sexToWire("F"), sexToWire("M"), sexToWire("other"), sexToWire("none")]).toEqual(["F", "M", "X", "X"]);
  });

  it("builds the change to save: months only for a baby, pregnancy only where asked", () => {
    expect(detailsToPatch(d({ years: "30", sex: "F", pregnancy: "pregnant" }))).toEqual({ sex: "F", ageYears: 30, ageMonths: 0, pregnancyStatus: "pregnant" });
    expect(detailsToPatch(d({ years: "40", sex: "M", pregnancy: "pregnant" }))).toEqual({ sex: "M", ageYears: 40, ageMonths: 0 });
    expect(detailsToPatch(d({ years: "1", months: "5", sex: "F" }))).toEqual({ sex: "F", ageYears: 1, ageMonths: 5 });
  });

  it("reads a person back into the form, and knows who is complete", () => {
    expect(detailsFromPerson({ ...base, ageYears: 32, sex: "M" })).toMatchObject({ years: "32", sex: "M" });
    expect(isComplete({ ...base, ageYears: 32, sex: "M" })).toBe(true);
    expect(isComplete({ ...base, sex: "M" })).toBe(false);
    expect(isComplete({ ...base, ageYears: 32 })).toBe(false);
    expect(isComplete(null)).toBe(false);
  });

  it("writes the one-line summary in each language", () => {
    const me = { ...base, ageYears: 32, sex: "M" as const };
    expect(detailsLine(me, "en")).toBe("Me · 32 · Male");
    expect(detailsLine(me, "hinglish")).toBe("Main · 32 · Purush");
    expect(detailsLine({ ...me, sex: "X" }, "en")).toBe("Me · 32 · Other");
    expect(detailsLine({ ...me, ageYears: 0, ageMonths: 6 }, "en")).toBe("Me · 6 months · Male");
    expect(detailsLine(base, "en")).toBe("Me · Add age and sex for this person first.");
  });
});

describe("Hindi and Hinglish", () => {
  it("every profile string has both, with the same placeholders", () => {
    for (const [key, entry] of Object.entries(PROFILE)) {
      const names = entry.en.match(/\{\w+\}/g) ?? [];
      for (const lang of ["hi", "hinglish"] as const) {
        expect(entry[lang].length, `${key} ${lang}`).toBeGreaterThan(0);
        for (const n of names) expect(entry[lang], `${key} ${lang}`).toContain(n);
      }
    }
    expect(tp("profile.continue", {}, "hi")).not.toBe(tp("profile.continue", {}, "en"));
    expect(tp("profile.nope", {}, "hi")).toBe("profile.nope");
  });
});
