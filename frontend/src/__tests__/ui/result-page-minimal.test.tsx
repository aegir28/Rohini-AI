import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const src = (p: string) => readFileSync(join(__dirname, "..", "..", p), "utf8");

describe("the finished review is the result and the top questions, nothing else", () => {
  const message = src("components/app/result-message.tsx");
  const summary = src("components/report/result-summary.tsx");
  const chat = src("components/chat/case-conversation.tsx");

  it("renders the overview and the top questions, with no action buttons", () => {
    expect(summary).toContain("result-overview");
    expect(summary).toContain("<TopQuestions");
    expect(summary).not.toMatch(/<Button|Share|Reanalyse|Download|PrintLink/);
    expect(message).toContain("<ResultSummary");
  });

  it("is shown in the case conversation, with no findings list, second-opinion card, big title or code line", () => {
    expect(chat).toContain("<ResultMessage");
    for (const gone of ["<ReportMessage", "<SecondOpinionCard", "caseStatusLine", "SEX_LABEL"]) expect(chat).not.toContain(gone);
  });

  it("has no separate result, analysis, questions, second-opinion, print or upload screens", () => {
    for (const dir of ["report", "analysis", "questions", "second-opinion", "print", "upload"]) {
      expect(() => readFileSync(join(__dirname, "..", "..", `app/(app)/cases/[caseId]/${dir}/page.tsx`))).toThrow();
    }
  });
});
