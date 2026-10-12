"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowRight } from "lucide-react";
import { ResultsGate } from "@/components/case/results-gate";
import { Dashboard } from "@/components/dashboard/dashboard";
import { PageIntro } from "@/components/layout/page-intro";
import { Legend } from "@/components/medical/legend";
import { ReportView } from "@/components/report/report-view";
import { buttonVariants } from "@/components/ui/button";
import { useAuth } from "@/features/auth/auth-context";
import { useCaseReport, useReport } from "@/features/case/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

/**
 * The report is a dashboard shown on this page only: there is no file to download, printing is switched off (see
 * globals.css) and the page carries a light watermark. Runs made before the dashboard existed have no dashboard data
 * and keep the earlier written report.
 */
export default function ReportPage() {
  const { caseId } = useParams<{ caseId: string }>();
  const { user } = useAuth();
  const report = useReport(caseId);
  const caseReport = useCaseReport(caseId);
  const dashboard = caseReport.data && !caseReport.data.blocked ? caseReport.data : null;
  return (
    <>
      <PageIntro title={t("report.title")}>A short, simple picture of your case.</PageIntro>
      <ResultsGate query={report} caseId={caseId}>
        {(r) => (
          <div className="space-y-10">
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
