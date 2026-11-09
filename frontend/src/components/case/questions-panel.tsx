"use client";

import { ResultsGate } from "@/components/case/results-gate";
import { QuestionList } from "@/components/medical/question-list";
import { useQuestions, useReport } from "@/features/case/hooks";
import { api } from "@/lib/api";
import { t } from "@/i18n";

/** The full question list with its progress count. Used inside the Result screen and on the Questions page. */
export function QuestionsPanel({ caseId }: { caseId: string }) {
  const q = useQuestions(caseId);
  const report = useReport(caseId);
  // The summary for a second-opinion doctor lives in the report; the question wording is the same list the report shows.
  const brief = report.data?.sections.find((s) => s.number === 10)?.items.find((i) => i.meta?.role === "second_opinion_brief");
  return (
    <ResultsGate query={q} caseId={caseId}>
      {(questions) => {
        const answered = questions.filter((x) => x.status === "answered").length;
        return (
          <div className="space-y-6">
            <p className="text-muted-foreground" aria-live="polite">{t("questions.progress", { a: answered, n: questions.length })}</p>
            <QuestionList questions={questions} onChange={(id, patch) => void api.updateQuestion(caseId, id, patch)} secondOpinionBrief={brief ? { text: brief.text, evidenceIds: brief.evidenceIds } : undefined} />
          </div>
        );
      }}
    </ResultsGate>
  );
}
