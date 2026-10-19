import { afterEach, describe, expect, it } from "vitest";
import { EVIDENCE_KEYS, setEvidenceLanguage, te, translatedKeys } from "./evidence-text";

afterEach(() => setEvidenceLanguage("en"));

describe("evidence strings in Hindi and Hinglish", () => {
  it("translates every evidence.* key", () => {
    expect(EVIDENCE_KEYS.length).toBeGreaterThan(0);
    for (const key of EVIDENCE_KEYS) {
      expect(translatedKeys()).toContain(key);
      expect(te(key, {}, "hi")).not.toBe(te(key, {}, "en"));
      // Hinglish is Roman script and may legitimately equal the English word (e.g. "Cross").
      expect(te(key, {}, "hinglish").length).toBeGreaterThan(0);
    }
  });

  it("keeps the placeholders of the English text", () => {
    for (const key of EVIDENCE_KEYS) {
      const names = te(key, {}, "en").match(/\{\w+\}/g) ?? [];
      for (const lang of ["hi", "hinglish"] as const) {
        const text = te(key, {}, lang);
        for (const n of names) expect(text).toContain(n);
      }
    }
  });

  it("falls back to English and follows the chosen language", () => {
    const key = EVIDENCE_KEYS[0];
    setEvidenceLanguage("hi");
    expect(te(key)).toBe(te(key, {}, "hi"));
    setEvidenceLanguage(undefined);
    expect(te(key)).toBe(te(key, {}, "en"));
  });
});
