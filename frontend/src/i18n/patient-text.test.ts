import { describe, expect, it } from "vitest";
import { en } from "./en";
import { hi } from "./hi";
import { staffEn } from "./staff";

// The same words `scripts/scan-patient-bundle.mjs` forbids in JavaScript that a patient page loads.
const FORBIDDEN = /specialist|\bagents?\b|perspectives|cross-?review|gemini|claude|\bgpt-|openai|anthropic|vertex ai/i;

describe("the shared patient text", () => {
  it("holds no internal names (staff labels live in i18n/staff.ts)", () => {
    const hits = Object.entries({ ...en, ...hi }).filter(([, v]) => FORBIDDEN.test(v)).map(([k]) => k);
    expect(hits).toEqual([]);
  });
  it("keeps the moved staff labels in the staff-only file, not in the patient text", () => {
    expect(Object.keys(staffEn).filter((k) => k in en || k in hi)).toEqual([]);
  });
});
