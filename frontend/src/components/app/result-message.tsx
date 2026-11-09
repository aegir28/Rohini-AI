"use client";

import { LoadingState } from "@/components/medical/states";
import { UrgentNote } from "@/components/app/report-message";
import { ResultSummary } from "@/components/report/result-summary";
import { pick, type Lang } from "@/domain/case-report";
import { useCaseReport, useReport } from "@/features/case/hooks";

/**
 * The finished review as one message in the case thread: the urgent note (only when there is one), the result in a few
 * plain lines, and the top questions for the doctor. The same two things as the Result screen, and nothing else.
 */
export function ResultMessage({ caseId, lang }: { caseId: string; lang: Lang }) {
  const report = useReport(caseId);
  const caseReport = useCaseReport(caseId);
  if (report.status === "loading" && caseReport.status === "loading") return <LoadingState rows={3} />;
  const dashboard = caseReport.data && !caseReport.data.blocked ? caseReport.data : null;
  const urgent = dashboard?.urgent;
  const urgentText = urgent?.show && urgent.text ? pick(urgent.text, lang) : null;
  return (
    <div className="space-y-5" data-testid="result-message">
      {urgent?.show && <UrgentNote text={urgentText} lang={lang} />}
      <ResultSummary report={report.data ?? null} caseReport={dashboard} />
    </div>
  );
}
