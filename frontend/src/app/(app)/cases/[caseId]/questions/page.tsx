"use client";

import { ResultsGate } from "@/components/case/results-gate";
import { PageIntro } from "@/components/layout/page-intro";
import { QuestionList } from "@/components/medical/question-list";
import { useQuestions, useReport } from "@/features/case/hooks";
import { api } from "@/lib/api";
import { useCaseId } from "@/lib/case-routes";
import { t } from "@/i18n";

export default function QuestionsPage() {
  const caseId = useCaseId();
  const q = useQuestions(caseId);
  const report = useReport(caseId);
  // The summary for a second-opinion doctor lives in the report; the question wording is the same list the report shows.
  const brief = report.data?.sections.find((s) => s.number === 10)?.items.find((i) => i.meta?.role === "second_opinion_brief");

  return (
    <>
      <PageIntro title={t("questions.title")}>
        {t("questions.intro")}
      </PageIntro>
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
    </>
  );
}
