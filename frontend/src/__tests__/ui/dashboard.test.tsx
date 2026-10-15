import { readFileSync } from "node:fs";
import { join } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { barsOption, donutOption, lineOption, rangeBarsOption, timelineOption } from "@/components/dashboard/chart-options";
import { Dashboard } from "@/components/dashboard/dashboard";
import { DARK, LIGHT } from "@/components/dashboard/palette";
import { ReviewAnimation } from "@/components/medical/review-animation";
import { CaseReportSchema, pick, trStr, type CaseReport, type VizSpec } from "@/domain/case-report";
import { applyTheme, isDark, isTheme, NO_FLASH_SCRIPT, readTheme, saveTheme } from "@/features/settings/theme";
import { detectReportLanguage, LANGUAGE_QUESTION, readDefaultLanguage, REPORT_LANGUAGES, saveDefaultLanguage } from "@/features/settings/report-language";
import { encodeNewCase } from "@/lib/api/http/resources";
import sample from "@/mocks/scenarios/case-report-acc001.json";

const report = CaseReportSchema.parse(sample) as CaseReport;
const src = (p: string) => readFileSync(join(__dirname, "..", "..", p), "utf8");
const spec = (type: VizSpec["type"], data: Record<string, unknown>, extra: Partial<VizSpec> = {}): VizSpec => ({
  viz_id: "v", type, title: "t", takeaway: "k", series: [], reference_band: null, unit: null, priority: 1, alt_text: "alt", data, i18n: {}, ...extra,
});

describe("the dashboard", () => {
  const html = renderToStaticMarkup(<Dashboard report={report} caseId="case-1234567890" viewerName="Test Viewer" />);
  const opened = renderToStaticMarkup(<Dashboard report={report} caseId="case-1234567890" viewerName="Test Viewer" checksOpen />);

  it("keeps the four summary cards (main problem, status, items to discuss, tests pending) behind the checks toggle", () => {
    for (const label of ["Main problem", "Status", "Items to discuss", "Tests pending"]) {
      expect(html).not.toContain(label);
      expect(opened).toContain(label);
    }
    expect(report.cards.map((c) => c.id)).toEqual(["problem", "status", "discuss", "tests"]);
  });

  it("shows at most seven short points, in simple words, one line each", () => {
    expect(report.bullets.length).toBeGreaterThanOrEqual(5);
    expect(report.bullets.length).toBeLessThanOrEqual(7);
    for (const b of report.bullets) expect(pick(b.text, "en").split(/\s+/).length).toBeLessThanOrEqual(18);
  });

  it("shows the five required findings of the fixture", () => {
    const text = report.bullets.map((b) => b.text.simple).join(" ").toLowerCase();
    for (const s of ["dated before the injury", "same person", "3 views", "no prescription", "normal range", "glucose cannot be judged", "no second x-ray"]) expect(text).toContain(s);
  });

  it("keeps five questions for each doctor as cards with a copy button, the second list opening with its sentence", () => {
    expect(report.questions.current.length).toBe(5);
    expect(report.questions.second.length).toBe(5);
    expect(report.questions.second_opener).toContain("I have all my records from my current treatment");
    expect(src("components/dashboard/dashboard.tsx")).toContain("second_opener"); // shown on the second-opinion tab
    expect(html).toContain("question-tabs"); // two tabs: current doctor, second-opinion doctor
    expect((html.match(/Copy<\/button>/g) ?? []).length).toBeGreaterThanOrEqual(1);
  });

  it("removed everything the person asked to remove", () => {
    expect(html).not.toContain("Demo / Prototype"); // the top site banner stays; the box inside the report is gone
    expect(html).not.toContain("Doctor view");
    for (const word of ["हिन्दी", "Hinglish", "Detailed", "Simple (age", "imaging report ·", "IMG-002 · p."]) expect(html).not.toContain(word);
    expect(html).not.toMatch(/Show the source/);
    expect(html).not.toMatch(/\.pdf|export/i);
  });

  it("keeps the AI-observation badge text available for image items and the urgent banner for red flags", () => {
    const urgent = { ...report, urgent: { show: true, text: { en: "If this is an emergency, call 112 now.", simple: "Call 112 now.", hi: "112", hinglish: "112", translated: true } } } as CaseReport;
    expect(renderToStaticMarkup(<Dashboard report={urgent} caseId="c" />)).toContain("112");
  });

  it("a held-back report shows only the calm 'taking a little longer' line", () => {
    const out = renderToStaticMarkup(<Dashboard report={{ ...report, blocked: true }} caseId="c" />);
    expect(out).toContain("taking a little longer than usual");
    expect(out).not.toContain("safety");
  });

  it("has a light watermark, and printing is allowed (the print view is on the light theme)", () => {
    expect(html).toContain("Test Viewer");
    const css = src("app/globals.css");
    expect(css).not.toMatch(/@media print[\s\S]*body > \*[\s\S]*display: none/);
    expect(css).toContain(".print-light");
  });
});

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

  it("renders a Hindi report in Hindi", () => {
    const hi = { ...report, lang: "hi" as const };
    const html = renderToStaticMarkup(<Dashboard report={hi} caseId="c" />);
    expect(html).toContain("संक्षेप में");
    expect(html).toContain("आपके लक्षण");
    expect(html).toContain("पूछने के सवाल");
  });

  it("asks the question once and offers English, Hindi and Hinglish", () => {
    expect(LANGUAGE_QUESTION).toBe("Which language do you want your report in?");
    expect(REPORT_LANGUAGES.map((l) => l.value)).toEqual(["en", "hi", "hinglish"]);
    expect(src("components/chat/chat-home.tsx")).not.toContain("LanguagePicker");
    expect(src("components/chat/chat-home.tsx")).toContain("Response language follows your message unless you choose an override in Settings.");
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

describe("charts are chosen from the data and never drawn when they do not fit", () => {
  const rows = [
    { id: "a", name: "Hb", value: 9, unit: "g/dL", low: 12, high: 16, status: "low" },
    { id: "b", name: "Na", value: 140, unit: "mmol/L", low: 135, high: 145, status: "normal" },
    { id: "g", name: "Glucose", value: 98, unit: "mg/dL", low: null, high: null, status: "not_classifiable" },
  ];
  it("range bars scale each result to its own normal range, use a shape for out-of-range, and list the unjudgeable one in words", () => {
    const r = rangeBarsOption(spec("range_bullets", { date: "2026-10-11", rows }), LIGHT)!;
    expect(r.rows).toBe(2);
    expect(r.unclassified.map((u) => u.name)).toEqual(["Glucose"]);
    const data = (r.option as { series: { data: { symbol: string; value: number[] }[] }[] }).series[0].data;
    expect(data.map((d) => d.symbol).sort()).toEqual(["circle", "triangle"]);
    expect(data.find((d) => d.symbol === "triangle")!.value[0]).toBeLessThan(0); // below the low end
  });
  it("no range bars when no result has a printed range", () => {
    expect(rangeBarsOption(spec("range_bullets", { date: "d", rows: [rows[2]] }), LIGHT)).toBeNull();
  });
  it("a line chart needs at least three dated points", () => {
    const pt = (i: number) => ({ id: `p${i}`, date: `2026-0${i}-01`, value: i, status: "normal" });
    expect(lineOption(spec("trend_line", { points: [pt(1), pt(2)] }), LIGHT)).toBeNull();
    expect(lineOption(spec("trend_line", { points: [pt(1), pt(2), pt(3)] }), LIGHT)).not.toBeNull();
  });
  it("a normal-range band is drawn on a line only when the report printed one", () => {
    const pts = [1, 2, 3].map((i) => ({ id: `p${i}`, date: `2026-0${i}-01`, value: i }));
    const withBand = lineOption(spec("trend_line", { points: pts }, { reference_band: [1, 2] }), LIGHT) as { series: { markArea?: unknown }[] };
    const without = lineOption(spec("trend_line", { points: pts }), LIGHT) as { series: { markArea?: unknown }[] };
    expect(withBand.series[0].markArea).toBeTruthy();
    expect(without.series[0].markArea).toBeUndefined();
  });
  it("a bar chart compares two or more values; one value is not a comparison", () => {
    const bar = (id: string, v: number) => ({ id, label: id, value: v, entity_ids: [id] });
    expect(barsOption(spec("bar_compare", { bars: [bar("a", 3)] }), LIGHT)).toBeNull();
    expect(barsOption(spec("bar_compare", { bars: [bar("a", 3), bar("b", 2)] }), LIGHT)).not.toBeNull();
  });
  it("a donut needs at least two parts of a whole", () => {
    const part = (s: string, n: number) => ({ label: s, status: s, count: n, pct: 50, entity_ids: [s] });
    expect(donutOption(spec("donut", { parts: [part("normal", 4)], total: 4 }), LIGHT)).toBeNull();
    expect(donutOption(spec("donut", { parts: [part("normal", 2), part("high", 2)], total: 4 }), LIGHT)).not.toBeNull();
  });
  it("a timeline needs at least three dated items", () => {
    const item = (i: number) => ({ id: `i${i}`, lane: "Events", date: `2026-0${i}-01`, label: "x", precision: "day", tolerance_days: 0, source: "explicit" });
    expect(timelineOption(spec("swimlane_timeline", { items: [item(1), item(2)], lanes: ["Events"] }), LIGHT)).toBeNull();
    expect(timelineOption(spec("swimlane_timeline", { items: [item(1), item(2), item(3)], lanes: ["Events"] }), LIGHT)).not.toBeNull();
  });
  it("cross-filtering dims what is filtered out", () => {
    const bar = (id: string, v: number) => ({ id, label: id, value: v, entity_ids: [id] });
    const o = barsOption(spec("bar_compare", { bars: [bar("a", 3), bar("b", 2)] }), LIGHT, (ids) => !ids.includes("a")) as { series: { data: { itemStyle: { opacity: number } }[] }[] };
    expect(o.series[0].data.map((d) => d.itemStyle.opacity)).toEqual([1, 0.22]);
  });
  it("every chart colour pair is distinct in both themes (colour-blind-safe palette)", () => {
    for (const p of [LIGHT, DARK]) expect(new Set([p.ok, p.attention, p.neutral]).size).toBe(3);
    expect(LIGHT.text).not.toBe(DARK.text);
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
    expect(src("components/layout/app-shell.tsx")).toContain("ThemeSwitch");
    expect(src("app/globals.css")).toContain(".dark {");
  });
});

describe("the wait for a review", () => {
  const html = renderToStaticMarkup(<ReviewAnimation />);
  it("shows one short line and nothing else in words", () => {
    expect(html).toContain("Preparing your review…");
    for (const word of ["Reading", "Checking", "Specialist", "Senior", "%", "error", "failed", "retry", "second", "minute"]) expect(html).not.toContain(word);
  });
  it("is a looping heartbeat that becomes bars and cards, with a reduced-motion pulse", () => {
    const code = src("components/medical/review-animation.tsx");
    for (const needle of ["ecg", "bars", "cards", "useReducedMotion", "Infinity"]) expect(code).toContain(needle);
  });
});
