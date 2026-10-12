import { readFileSync } from "node:fs";
import { join } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { CaseReportView } from "@/components/casereport/case-report-view";
import { CaseReportProvider } from "@/components/casereport/context";
import { VizFrame } from "@/components/casereport/viz";
import { CaseReportSchema, pick, untranslated, type CaseReport } from "@/domain/case-report";
import sample from "@/mocks/scenarios/case-report-acc001.json";

const report = CaseReportSchema.parse(sample) as CaseReport;
const ctx = (r: CaseReport = report) => ({ report: r, caseId: "case-1234567890", lang: "en" as const, level: "detailed" as const, openEvidence: () => {}, imageUrls: {} });

describe("case_report.v3 contract", () => {
  it("accepts the report the backend engine builds for the fixture", () => {
    expect(report.schema_version).toBe("case_report.v3");
    expect(report.guard.status).not.toBe("blocked");
  });

  it("has no file, download, export or print key anywhere", () => {
    expect(JSON.stringify(sample)).not.toMatch(/"[a-z_]*(pdf|download|export|print_url)[a-z_]*"\s*:/i);
  });

  it("rejects an unknown top-level field (the contract is strict)", () => {
    expect(CaseReportSchema.safeParse({ ...sample, download_url: "x" }).success).toBe(false);
  });

  it("keeps at most six visuals, each with a text alternative, and never a pie", () => {
    expect(report.visuals.length).toBeLessThanOrEqual(6);
    for (const v of report.visuals) {
      expect(v.alt_text.length).toBeGreaterThan(0);
      expect(v.type).not.toMatch(/pie/);
    }
  });

  it("every claim carries source entity ids that resolve in the evidence map", () => {
    for (const section of [report.summary, report.alerts, report.findings, report.labs, report.gaps]) {
      for (const item of section) {
        expect(item.evidence.length).toBeGreaterThan(0);
        expect(item.evidence.some((id) => id in report.evidence_map)).toBe(true);
      }
    }
  });
});

describe("language and reading level", () => {
  const item = report.alerts[0];
  it("picks the plain-language wording for the simple level and the Hindi wording for Hindi", () => {
    expect(pick(item.text, "en", "simple")).toBe(item.text.simple);
    expect(pick(item.text, "en", "detailed")).toBe(item.text.en);
    expect(pick(item.text, "hi", "detailed")).toBe(item.text.hi);
    expect(pick(item.text, "hinglish", "simple")).toBe(item.text.hinglish);
  });
  it("says when a line is only available in English", () => {
    expect(untranslated({ en: "a", simple: "a", hi: "a", hinglish: "a", translated: false }, "hi")).toBe(true);
    expect(untranslated({ en: "a", simple: "a", hi: "a", hinglish: "a", translated: false }, "en")).toBe(false);
  });
});

describe("every chart renders from its spec", () => {
  for (const spec of report.visuals) {
    it(spec.type, () => {
      const html = renderToStaticMarkup(
        <CaseReportProvider value={ctx()}>
          <VizFrame spec={spec} />
        </CaseReportProvider>,
      );
      expect(html).toContain(spec.title);
      expect(html).toContain("Text version");
    });
  }

  it("the range-bullet board uses a shape as well as a colour for an out-of-range value", () => {
    const spec = {
      ...report.visuals[0],
      type: "range_bullets" as const,
      title: "t",
      data: { date: "2026-01-01", rows: [{ id: "a", name: "Hb", value: 5, unit: "g/dL", low: 12, high: 16, status: "low" }, { id: "b", name: "Na", value: 140, unit: "mmol/L", low: 135, high: 145, status: "normal" }] },
    };
    const html = renderToStaticMarkup(<CaseReportProvider value={ctx()}><VizFrame spec={spec} /></CaseReportProvider>);
    expect(html).toContain("<polygon");
    expect(html).toContain("<circle");
    expect(html).toContain("below range");
  });

  it("a malformed spec falls back to its text instead of breaking", () => {
    const spec = { ...report.visuals[0], type: "trend_line" as const, data: { points: "nope" } };
    expect(() => renderToStaticMarkup(<CaseReportProvider value={ctx()}><VizFrame spec={spec} /></CaseReportProvider>)).not.toThrow();
  });
});

describe("the report page", () => {
  const html = renderToStaticMarkup(<CaseReportView report={report} caseId="case-1234567890" viewerName="Test Viewer" />);
  it("shows the prototype banner, the watermark and the disclaimer", () => {
    expect(html).toContain("Demo / Prototype");
    expect(html).toContain("Test Viewer");
    expect(html).toContain("case-123");
    expect(html).toContain("not a diagnosis");
  });
  it("opens the second-opinion list with the required sentence", () => {
    expect(html).toContain("I have the full records of my treatment so far");
  });
  it("labels an AI observation", () => {
    expect(html).toContain("AI observation - needs clinician confirmation");
  });
  it("offers language and reading-level switches and a doctor view, but no download", () => {
    expect(html).toContain("Hinglish");
    expect(html).toContain("Simple (age 9-10)");
    expect(html).toContain("Doctor view");
    expect(html).not.toMatch(/download|\.pdf|export/i);
  });
  it("shows the emergency banner with 112 when a red-flag symptom is recorded", () => {
    const urgent = { ...report, urgent: { show: true, text: { en: "If this is an emergency, call 112 now.", simple: "Call 112.", hi: "112", hinglish: "112", translated: true } } } as CaseReport;
    expect(renderToStaticMarkup(<CaseReportView report={urgent} caseId="c" />)).toContain("112");
  });
  it("a blocked report is not shown", () => {
    const blocked = { ...report, guard: { ...report.guard, status: "blocked" as const } };
    const out = renderToStaticMarkup(<CaseReportView report={blocked} caseId="c" />);
    expect(out).toContain("held back by a safety check");
    expect(out).not.toContain("Doctor view");
  });
});

describe("protection that lives in the page", () => {
  const css = readFileSync(join(__dirname, "..", "..", "app", "globals.css"), "utf8");
  it("hides everything when printing and says so", () => {
    expect(css).toMatch(/@media print[\s\S]*body > \*[\s\S]*display: none/);
    expect(css).toContain("Printing is turned off");
  });
});
