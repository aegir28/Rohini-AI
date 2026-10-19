import { readFileSync } from "node:fs";
import { join } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { Dashboard } from "@/components/dashboard/dashboard";
import { PrintableReport } from "@/components/report/printable-report";
import { CaseReportSchema, type CaseReport } from "@/domain/case-report";
import { isReanalyseRequest } from "@/lib/chat/intent";
import fever from "@/mocks/scenarios/case-report-fever001.json";
import acc from "@/mocks/scenarios/case-report-acc001.json";
import fever003 from "@/mocks/scenarios/case-report-fever003.json";

const src = (p: string) => readFileSync(join(__dirname, "..", "..", p), "utf8");
const feverReport = CaseReportSchema.parse(fever) as CaseReport;
const accReport = CaseReportSchema.parse(acc) as CaseReport;
const simple = renderToStaticMarkup(<Dashboard report={feverReport} caseId="case-fever-1234" />);
const detailed = renderToStaticMarkup(<Dashboard report={feverReport} caseId="case-fever-1234" checksOpen />);
const text = (html: string) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");

describe("the simple default view", () => {
  it("shows results and outcomes in the agreed order", () => {
    const order = ["section-in-short", "section-symptoms", "section-conditions", "section-prescription", "section-tests", "section-next", "qs", "section-urgent-help"];
    const at = order.map((id) => simple.indexOf(id));
    expect(at.every((n) => n >= 0)).toBe(true);
    expect([...at].sort((a, b) => a - b)).toEqual(at);
  });

  it("has the symptoms with durations, the possible conditions with the 'not a diagnosis' line, and no red flags for this case", () => {
    const t = text(simple);
    expect(t).toContain("Fever, on and off, for about 17 days");
    expect(t).toContain("A viral infection that is lasting longer than usual");
    expect(t).toContain("These are possibilities to discuss with your doctor, not a diagnosis.");
    expect(simple).not.toContain("red-flags");
  });

  it("explains the prescription and the tests separately, in plain words, with a colour dot and a word", () => {
    const t = text(simple);
    expect(t).toContain("an antibiotic that fights germs");
    expect(t).toContain("All your courses have ended");
    expect(t).toContain("Like a smoke alarm in your body");
    expect(simple).toContain("tests-short");
    expect(simple).toContain("rx-lines");
    expect(simple).toMatch(/bg-alert|bg-watch/);
    expect(detailed).toContain("test-cards"); // the full list of results is in the details
  });

  it("hides every analysis detail behind one toggle that is closed by default", () => {
    expect(simple).toContain('data-testid="checks-toggle"');
    expect(simple).toContain("Show how Agent Jenny checked this");
    expect(simple).not.toContain('data-testid="checks-body"');
    for (const detail of ["Summary", "case-visuals", "Things to discuss", "short-points", "Main problem"]) expect(simple).not.toContain(detail);
    expect(detailed).toContain('data-testid="checks-body"');
    expect(detailed).toContain("Hide how Agent Jenny checked this");
    expect(detailed).toContain("Main problem");
  });

  it("shows nothing technical by default: no ids, no 'AI observation', no specialist names, no file words", () => {
    const t = text(simple);
    expect(t).not.toMatch(/\bIMG-\d+|imaging_report|\bdoc_\d+|_01\b|AI observation|specialist|\.pdf|page \d/i);
  });

  it("is short: no chart in the default view, only the results that need attention, one line for the rest", () => {
    expect(simple).not.toContain("echarts");
    expect(simple).not.toContain("test-cards");
    expect(text(simple)).toContain("All your other 7 results are normal.");
  });

  it("leaves a section out when it has nothing to say, and the order follows the case type", () => {
    expect(feverReport.default_sections).toEqual(["in_short", "symptoms", "possible_conditions", "prescription", "test_cards", "next_steps", "questions", "urgent"]);
    expect(accReport.default_sections).toContain("images");
    const injury = renderToStaticMarkup(<Dashboard report={accReport} caseId="c-acc-1234567" />);
    expect(injury).not.toContain("section-prescription");
    expect(text(injury)).toContain("A broken bone that is healing");
    expect(text(injury)).not.toMatch(/dengue|CRP/);
  });

  it("is mobile first: single column, 16px or larger text, no fixed widths", () => {
    const view = src("components/dashboard/simple-view.tsx");
    expect(view).not.toMatch(/text-\[(?:1[0-5]|[0-9])px\]|text-xs/);
    expect((view.match(/text-sm/g) ?? []).length).toBeLessThanOrEqual(8); // only small labels; results and meanings are 16px or more
    expect(view).not.toMatch(/w-\[\d+px\]|min-w-\[\d+/);
  });

  it("remembers the person's choice about the toggle", () => {
    const code = src("components/dashboard/dashboard.tsx");
    expect(code).toContain("sevoai.showChecks");
    expect(code).toMatch(/localStorage\.setItem\(CHECKS_KEY/);
  });
});

describe("the short-report limits hold for every case, on screen and in the document", () => {
  const noisy = CaseReportSchema.parse(fever003) as CaseReport;
  const cases = { fever: feverReport, injury: accReport, noisy };
  it.each(Object.entries(cases))("%s: the default view stays within the limits", (_name, r) => {
    expect(r.in_short.length).toBeLessThanOrEqual(4);
    expect(r.symptoms.length).toBeLessThanOrEqual(8);
    expect(r.conditions.length).toBeLessThanOrEqual(3);
    expect(r.next_steps_short.length).toBeLessThanOrEqual(3);
    expect(r.questions.current.length).toBeLessThanOrEqual(5);
    expect(r.questions.second.length).toBeLessThanOrEqual(5);
    expect(r.default_words).toBeLessThanOrEqual(450);
    for (const i of r.in_short) expect(i.text.en.split(/\s+/).length).toBeLessThanOrEqual(16);
    for (const c of r.conditions) {
      expect(c.why.en.split(/\s+/).length).toBeLessThanOrEqual(16);
      expect((c.confirm?.en ?? "").split(/\s+/).length).toBeLessThanOrEqual(13);
    }
    for (const q of [...r.questions.current, ...r.questions.second]) expect(q.text.split(/\s+/).length).toBeLessThanOrEqual(21);
  });
  it.each(Object.entries(cases))("%s: no empty labels and no raw sentences in the default view", (_name, r) => {
    const html = text(renderToStaticMarkup(<Dashboard report={r} caseId="case-limits-1234" />));
    expect(html).not.toMatch(/cannot be judged|not classified|not enough information|\bunknown\b|\bN\/A\b/i);
    expect(r.symptoms.every((s) => s.group !== "other")).toBe(true);
    expect(html).not.toMatch(/\bmy appetite|difficult for me|i am feeling/i);
  });
  it("shows the noisy fever case as a short summary: one line for the normal results, one line per medicine, a matching title", () => {
    const html = text(renderToStaticMarkup(<Dashboard report={noisy} caseId="case-noisy-12345" />));
    expect(html).toContain("of your 26 results");
    expect(html).toContain("All your other");
    expect(html).toContain("1 medicine could not be read clearly");
    expect(noisy.title_suggestion).toMatch(/^Fever and cough \(/);
    expect(noisy.symptoms.map((s) => s.text.en)).toEqual(expect.arrayContaining(["Low appetite", "Poor sleep", "Weak and tired"]));
    expect(html).not.toMatch(/all the time|every day|daily|severe/i);
  });
});

describe("the printable report", () => {
  const html = renderToStaticMarkup(<PrintableReport report={feverReport} caseName="Fever case" version={2} generatedOn="13 October 2026" />);
  it("carries the case name, the version, the date and the whole simple view, on the light theme", () => {
    const t = text(html);
    expect(html).toContain("print-light");
    for (const s of ["Fever case", "Report v2", "13 October 2026", "In short", "Your symptoms", "What doctors usually consider", "Your prescription", "Your test reports", "What to do next", "Questions to ask", "When to get help urgently"]) expect(t).toContain(s);
    expect(t).toContain("All your other 7 results are normal.");
    expect(t).toContain("I have all my records from my current treatment.");
    expect(t).toContain(feverReport.disclaimer.simple.slice(0, 30));
    expect(html).not.toContain("full-analysis");
  });
  it("adds the internal review pages only for the administrator's full analysis", () => {
    const withFull = renderToStaticMarkup(
      <PrintableReport report={feverReport} caseName="x" version={1} generatedOn="d" full={{ run_id: "r", artifacts: [{ kind: "specialist", key: "cardiology", status: "ok", payload: { status: "ok", report: { name: "Cardiology", findings: [{ text: "A finding" }] } } }, { kind: "quality_log", key: "-", status: "ok", payload: { fixes: [] } }] }} />,
    );
    expect(withFull).toContain("full-analysis");
    expect(text(withFull)).toContain("Cardiology");
    expect(text(withFull)).toContain("A finding");
  });
  it("is reached from a small menu, logs the download, and is admin-gated for the full analysis", () => {
    expect(src("components/report/report-menu.tsx")).toMatch(/useIsAdmin[\s\S]*download-full/);
    expect(src("app/(app)/cases/[caseId]/print/page.tsx")).toContain("logReportDownload");
    expect(src("app/(app)/cases/[caseId]/report/page.tsx")).toContain("ReportMenu");
  });
});

describe("re-analyse in the chat", () => {
  it("is still recognised", () => {
    expect(isReanalyseRequest("Reanalyze please")).toBe(true);
  });
});

describe("what the review team found", () => {
  const item = (en: string, specialist: string) => ({ text: { en, simple: en, hi: en, hinglish: en, translated: false }, evidence: ["obs_01"], badge: null, specialist, importance: "high" });
  const withTeam = CaseReportSchema.parse({
    ...fever,
    team_findings: { default: [item("Her CRP is raised and has not come down.", "Infectious disease")], details: [item("The platelet count is a little low.", "Haematology")] },
  }) as CaseReport;
  it("puts the verified findings that matter in the simple view and the others in the details", () => {
    const simpleHtml = renderToStaticMarkup(<Dashboard report={withTeam} caseId="c" />);
    const detailHtml = renderToStaticMarkup(<Dashboard report={withTeam} caseId="c" checksOpen />);
    expect(text(simpleHtml)).toContain("Her CRP is raised and has not come down. (Infectious disease)");
    expect(text(simpleHtml)).not.toContain("platelet count is a little low");
    expect(text(detailHtml)).toContain("The platelet count is a little low. (Haematology)");
  });
  it("shows nothing when the team found nothing verified", () => {
    expect(simple).not.toContain("team-default");
    expect(CaseReportSchema.parse(fever).team_findings).toEqual({ default: [], details: [] });
  });
});
