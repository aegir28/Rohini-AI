"use client";

import { useParams } from "next/navigation";
import { Printer } from "lucide-react";
import { ResultsGate } from "@/components/case/results-gate";
import { PageIntro } from "@/components/layout/page-intro";
import { QuestionList } from "@/components/medical/question-list";
import { Button } from "@/components/ui/button";
import { useQuestions, useReport } from "@/features/case/hooks";
import { api } from "@/lib/api";

export default function QuestionsPage() {
  const { caseId } = useParams<{ caseId: string }>();
  const q = useQuestions(caseId);
  const report = useReport(caseId);
  // The summary for a second-opinion doctor lives in the report; the question wording is the same list the report shows.
  const brief = report.data?.sections.find((s) => s.number === 10)?.items.find((i) => i.meta?.role === "second_opinion_brief");

  return (
    <>
      <PageIntro
        title="Questions to take to your doctor"
        action={
          q.data ? (
            <Button variant="outline" onClick={() => window.print()}>
              <Printer aria-hidden data-icon="inline-start" /> Print
            </Button>
          ) : undefined
        }
      >
        Made from your own reports: the gaps, the unclear parts and the treatment you were offered. Bring them to your visit and mark them off as you go.
      </PageIntro>
      <ResultsGate query={q} caseId={caseId}>
        {(questions) => {
          const answered = questions.filter((x) => x.status === "answered").length;
          return (
            <div className="space-y-6">
              <p className="text-muted-foreground" aria-live="polite">{answered} of {questions.length} answered</p>
              <QuestionList questions={questions} onChange={(id, patch) => void api.updateQuestion(caseId, id, patch)} secondOpinionBrief={brief ? { text: brief.text, evidenceIds: brief.evidenceIds } : undefined} />
            </div>
          );
        }}
      </ResultsGate>
    </>
  );
}
