import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const src = (p: string) => readFileSync(join(__dirname, "..", "..", p), "utf8");

describe("the Result screen shows only the result and the top questions", () => {
  const page = src("app/(app)/cases/[caseId]/report/page.tsx");
  const summary = src("components/report/result-summary.tsx");

  it("has no 'More details' fold, dashboard, full report, version bar or evidence below the result", () => {
    for (const gone of ["<details", "more-details", "Dashboard", "ReportView", "VersionBar", "EvidenceReview", "QuestionsPanel", "SecondOpinionBrief", "ReportErrorButton"]) {
      expect(page).not.toContain(gone);
    }
  });

  it("renders the overview and the top questions, with no action buttons", () => {
    expect(summary).toContain("result-overview");
    expect(summary).toContain("<TopQuestions");
    expect(summary).not.toMatch(/<Button|Share|Reanalyse|Download|PrintLink/);
  });
});

describe("the case chat shows the same minimal result", () => {
  const chat = src("components/chat/case-conversation.tsx");
  it("uses the result message, with no findings list, second-opinion card or case code line", () => {
    expect(chat).toContain("<ResultMessage");
    for (const gone of ["<ReportMessage", "<SecondOpinionCard", "caseStatusLine"]) expect(chat).not.toContain(gone);
  });
});
