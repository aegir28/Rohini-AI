import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { CaseReportSchema } from "@/domain/case-report";
import { OVERVIEW_MAX_LINES, OVERVIEW_MAX_WORDS, buildOverview, clipWords } from "@/components/report/overview";

const DIR = join(process.cwd(), "src", "mocks", "scenarios");
const reports = readdirSync(DIR)
  .filter((f) => /^case-report-.*\.json$/.test(f))
  .map((f) => ({ name: f, report: CaseReportSchema.parse(JSON.parse(readFileSync(join(DIR, f), "utf8"))) }));
const words = (s: string) => s.split(/\s+/).filter(Boolean).length;

describe("the short result", () => {
  it("has reports to check", () => expect(reports.length).toBeGreaterThanOrEqual(3));

  it.each(reports)("is 4 to 8 short lines for $name", ({ report }) => {
    const lines = buildOverview(report, "You are 52 and have type 2 diabetes. Since January you have had chest tightness.", "en");
    expect(lines.length).toBeGreaterThanOrEqual(4);
    expect(lines.length).toBeLessThanOrEqual(OVERVIEW_MAX_LINES);
    for (const l of lines) expect(words(l)).toBeLessThanOrEqual(OVERVIEW_MAX_WORDS + 2);
  });

  it.each(reports)("never says where a fact was found, and repeats no line, for $name", ({ report }) => {
    const lines = buildOverview(report, "", "en");
    expect(lines.join(" ")).not.toMatch(/found in your|in your papers|in your report|mentioned in (the|your)|your records say/i);
    expect(new Set(lines.map((l) => l.toLowerCase())).size).toBe(lines.length);
  });

  it("puts the case sentence first and the next step last", () => {
    const { report } = reports[0];
    const lines = buildOverview(report, "First the case.", "en");
    expect(lines[0]).toBe("First the case.");
    if (report.next_steps_short[0]) expect(lines.at(-1)).toContain(report.next_steps_short[0].text.simple.slice(0, 12));
  });

  it("works with no report at all and with an empty sentence", () => {
    expect(buildOverview(null, "", "en")).toEqual([]);
    expect(buildOverview(null, "Only this.", "en")).toEqual(["Only this."]);
  });

  it("shows the specialists' verified findings when the report has them", () => {
    const withTeam = reports.find((r) => r.report.team_findings.default.length > 0);
    if (!withTeam) return; // the mock reports may carry none: the rule is covered by the next test
    const lines = buildOverview(withTeam.report, "", "en");
    expect(lines.join(" ")).toContain(clipWords(withTeam.report.team_findings.default[0].text.simple).slice(0, 15));
  });

  it("puts a specialist finding in the overview (built report)", () => {
    const base = reports[0].report;
    const report = {
      ...base,
      team_findings: {
        details: [],
        default: [{ text: { en: "The pain on climbing stairs fits the narrowing the angiogram showed.", simple: "The pain on climbing stairs fits the narrowing the angiogram showed.", hi: "", hinglish: "" }, evidence: ["e1"], badge: null, specialist: "Cardiology" }],
      },
    };
    expect(buildOverview(report, "", "en")).toContain("The pain on climbing stairs fits the narrowing the angiogram showed.");
  });
});

describe("clipWords", () => {
  it("keeps a short line as it is", () => expect(clipWords("Fever for 5 days.")).toBe("Fever for 5 days."));
  it("cuts a long line at a sentence end, not in the middle of a phrase", () => {
    const long = "Fever and cough for two weeks. " + "The doctor advised many tests and several medicines to be taken for a long time afterwards and again. ".repeat(3);
    expect(clipWords(long, 20)).toBe("Fever and cough for two weeks.");
  });
  it("never ends on a connecting word", () => {
    expect(clipWords("one two three four five six seven eight nine ten and the", 11)).not.toMatch(/\b(and|the)\.?$/);
  });
});
