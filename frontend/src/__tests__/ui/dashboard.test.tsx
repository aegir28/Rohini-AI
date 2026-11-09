import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { CaseReportSchema, pick, trStr, type CaseReport, type VizSpec } from "@/domain/case-report";
import { applyTheme, isDark, isTheme, NO_FLASH_SCRIPT, readTheme, saveTheme } from "@/features/settings/theme";
import { detectReportLanguage, LANGUAGE_QUESTION, readDefaultLanguage, REPORT_LANGUAGES, saveDefaultLanguage } from "@/features/settings/report-language";
import { encodeNewCase } from "@/lib/api/http/resources";
import sample from "@/mocks/scenarios/case-report-acc001.json";

const report = CaseReportSchema.parse(sample) as CaseReport;
const src = (p: string) => readFileSync(join(__dirname, "..", "..", p), "utf8");

describe("the report is written in the language chosen for the case", () => {
  it("picks the Hindi and Hinglish wording, and falls back to English for what was not translated", () => {
    const b = report.bullets[0];
    expect(pick(b.text, "hi")).toBe(b.text.hi);
    expect(pick(b.text, "hinglish")).toBe(b.text.hinglish);
    expect(pick(b.text, "en")).toBe(b.text.simple); // the report is always the simple version
    expect(trStr("Hello", { hi: "नमस्ते" }, "hi")).toBe("नमस्ते");
    expect(trStr("Hello", {}, "hi")).toBe("Hello");
    expect(trStr("Hello", { hi: "x" }, "en")).toBe("Hello");
  });

  it("asks the question once and offers English, Hindi and Hinglish", () => {
    expect(LANGUAGE_QUESTION).toBe("Which language do you want your report in?");
    expect(REPORT_LANGUAGES.map((l) => l.value)).toEqual(["en", "hi", "hinglish"]);
    expect(src("components/chat/chat-home.tsx")).not.toContain("LanguagePicker");
  expect(detectReportLanguage("Mujhe dard hai aur bukhar hai")).toBe("hinglish");
  expect(detectReportLanguage("मुझे दर्द और बुखार है")).toBe("hi");
    expect(encodeNewCase({ concern: "c", ageYears: 1, sex: "F", reportLanguage: "hinglish" })).toMatchObject({ report_language: "hinglish" });
    expect(encodeNewCase({ concern: "c", ageYears: 1, sex: "F" })).not.toHaveProperty("report_language");
  });

  it("remembers the default for new cases on this device, falling back to automatic detection", () => {
    const store = new Map<string, string>();
    const ls = { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => void store.set(k, v) };
    (globalThis as unknown as { window: unknown }).window = { localStorage: ls };
    try {
      expect(readDefaultLanguage()).toBe("auto");
      saveDefaultLanguage("hi");
      expect(readDefaultLanguage()).toBe("hi");
    } finally {
      delete (globalThis as unknown as { window?: unknown }).window;
    }
  });

  it("can be changed later in Profile settings", () => {
    expect(src("app/(app)/profile/page.tsx")).toContain("ProfileLanguage");
    expect(src("components/case/profile-language.tsx")).toContain("setReportLanguage");
  });
});

describe("the theme switch", () => {
  const withStorage = (fn: () => void) => {
    const store = new Map<string, string>();
    (globalThis as unknown as { window: unknown }).window = {
      localStorage: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => void store.set(k, v) },
    };
    try {
      fn();
    } finally {
      delete (globalThis as unknown as { window?: unknown }).window;
    }
  };
  it("knows light, dark and system, and system follows the device", () => {
    expect(isTheme("light") && isTheme("dark") && isTheme("system") && !isTheme("blue")).toBe(true);
    expect(isDark("system", true)).toBe(true);
    expect(isDark("system", false)).toBe(false);
    expect(isDark("light", true)).toBe(false);
    expect(isDark("dark", false)).toBe(true);
  });
  it("saves the choice per user and defaults to dark (the design is dark first)", () => {
    withStorage(() => {
      expect(readTheme("a@x.test")).toBe("dark");
      saveTheme("a@x.test", "dark");
      saveTheme("b@x.test", "light");
      expect(readTheme("a@x.test")).toBe("dark");
      expect(readTheme("B@x.test")).toBe("light");
      expect(readTheme("c@x.test")).toBe("dark");
    });
  });
  it("applies the dark class to the page", () => {
    const classes = new Set<string>();
    (globalThis as unknown as { document: unknown; window: unknown }).document = {
      documentElement: { classList: { toggle: (c: string, on: boolean) => (on ? classes.add(c) : classes.delete(c)) }, style: {} },
      querySelector: () => null,
    };
    (globalThis as unknown as { window: unknown }).window = { matchMedia: () => ({ matches: false }) };
    try {
      applyTheme("dark");
      expect(classes.has("dark")).toBe(true);
      applyTheme("light");
      expect(classes.has("dark")).toBe(false);
    } finally {
      delete (globalThis as unknown as { document?: unknown }).document;
      delete (globalThis as unknown as { window?: unknown }).window;
    }
  });
  it("paints before the first frame and is in the header", () => {
    expect(NO_FLASH_SCRIPT).toContain("prefers-color-scheme");
    expect(src("app/(app)/profile/page.tsx")).toContain("ThemeSwitch");
    expect(src("app/globals.css")).toContain(".dark {");
  });
});

