"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowRight } from "lucide-react";
import { ResultsGate } from "@/components/case/results-gate";
import { Dashboard } from "@/components/dashboard/dashboard";
import { PageIntro } from "@/components/layout/page-intro";
import { Legend } from "@/components/medical/legend";
import { ReanalyseButton } from "@/components/report/reanalyse";
import { ReportErrorButton } from "@/components/report/report-error-button";
import { ReportMenu } from "@/components/report/report-menu";
import { ReportView } from "@/components/report/report-view";
import { VersionBar } from "@/components/report/version-bar";
import { buttonVariants } from "@/components/ui/button";
import { useAuth } from "@/features/auth/auth-context";
import { useCaseReport, useReport, useRunCaseReport } from "@/features/case/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

/**
 * The report is a dashboard. The simple view shows results and outcomes; the checks are behind one toggle. A small menu
 * downloads the report (the print view, saved as a PDF), and printing works normally. Runs made before the dashboard existed have no dashboard data
 * and keep the earlier written report. Older versions (v1, v2 ...) are read by run id; the newest is the default.
 */
export default function ReportPage() {
  const { caseId } = useParams<{ caseId: string }>();
  const { user } = useAuth();
  const [pickedRun, setPickedRun] = useState<string | null>(null);
  const report = useReport(caseId);
  const caseReport = useCaseReport(caseId);
  const older = useRunCaseReport(pickedRun ?? undefined, pickedRun !== null);
  const shown = pickedRun ? older.data : caseReport.data;
  const dashboard = shown && !shown.blocked ? shown : null;
  return (
    <>
      <PageIntro title={t("report.title")}>A short, simple picture of your case.</PageIntro>
      <ResultsGate query={report} caseId={caseId}>
        {(r) => (
          <div className="space-y-10">
            <div className="no-print flex flex-wrap gap-2">
              <ReanalyseButton caseId={caseId} />
              <ReportErrorButton caseId={caseId} runId={pickedRun ?? undefined} />
              <ReportMenu caseId={caseId} runId={pickedRun} />
            </div>
            <VersionBar caseId={caseId} selected={pickedRun} onSelect={setPickedRun} />
            {dashboard ? (
              <Dashboard report={dashboard} caseId={caseId} viewerName={user?.displayName || user?.email || undefined} />
            ) : (
              <>
                <ReportView report={r} caseId={caseId} />
                <Legend />
              </>
            )}
            <div className="no-print border-t pt-10">
              <Link href={`/cases/${caseId}/questions`} className={cn(buttonVariants({ size: "lg" }), "h-14 rounded-2xl px-8 text-base")}>
                See what to ask your doctors <ArrowRight aria-hidden data-icon="inline-end" />
              </Link>
            </div>
          </div>
        )}
      </ResultsGate>
    </>
  );
}
