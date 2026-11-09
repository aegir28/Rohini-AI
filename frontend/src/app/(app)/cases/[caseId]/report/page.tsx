"use client";

import { ResultsGate } from "@/components/case/results-gate";
import { BRAND } from "@/config/brand";
import { LoadingState } from "@/components/medical/states";
import { ResultSummary } from "@/components/report/result-summary";
import { DisclaimerNote } from "@/components/layout/disclaimer-bar";
import { useCaseReport, useReport } from "@/features/case/hooks";
import { t } from "@/i18n";
import { useCaseId } from "@/lib/case-routes";

/**
 * The Result screen shows two things and nothing else: the result in a few plain lines, and the top questions to ask
 * the doctor. No tabs, no folds, no buttons, no report below. (The full report, evidence and older versions are still
 * reachable by their own addresses: /analysis, /questions, /second-opinion.) One small safety line closes the page.
 * There is no download or PDF.
 */
export default function ReportPage() {
  const caseId = useCaseId();
  const report = useReport(caseId);
  const caseReport = useCaseReport(caseId);
  const dashboard = caseReport.data && !caseReport.data.blocked ? caseReport.data : null;
  const body = (r: NonNullable<typeof report.data> | null) => (
    <div className="space-y-10">
      <ResultSummary report={r} caseReport={dashboard} />
      <DisclaimerNote />
    </div>
  );
  return (
    <>
      <title>{`${t("rs.title")} · ${BRAND.name}`}</title>
      {dashboard ? (
        body(report.data ?? null)
      ) : caseReport.status === "loading" ? (
        <LoadingState rows={3} />
      ) : (
        <ResultsGate query={report} caseId={caseId}>
          {(r) => body(r)}
        </ResultsGate>
      )}
    </>
  );
}
