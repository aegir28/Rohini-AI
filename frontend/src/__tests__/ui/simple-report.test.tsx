import { describe, expect, it } from "vitest";
import { CaseReportSchema, type CaseReport } from "@/domain/case-report";
import { isReanalyseRequest } from "@/lib/chat/intent";
import fever from "@/mocks/scenarios/case-report-fever001.json";
import acc from "@/mocks/scenarios/case-report-acc001.json";
import fever003 from "@/mocks/scenarios/case-report-fever003.json";

const feverReport = CaseReportSchema.parse(fever) as CaseReport;
const accReport = CaseReportSchema.parse(acc) as CaseReport;

describe("the short-report limits hold for every case, for the data behind the result", () => {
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
});

describe("the report's section order follows the case type", () => {
  it("leaves a section out when it has nothing to say", () => {
    expect(feverReport.default_sections).toEqual(["in_short", "symptoms", "possible_conditions", "prescription", "test_cards", "next_steps", "questions", "urgent"]);
    expect(accReport.default_sections).toContain("images");
  });
});

describe("re-analyse in the chat", () => {
  it("is still recognised", () => {
    expect(isReanalyseRequest("Reanalyze please")).toBe(true);
  });
});

describe("what the review team found", () => {
  it("has no verified team findings by default", () => {
    expect(CaseReportSchema.parse(fever).team_findings).toEqual({ default: [], details: [] });
  });
});
