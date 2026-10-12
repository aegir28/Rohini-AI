"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowRight } from "lucide-react";
import { CaseReportView } from "@/components/casereport/case-report-view";
import { ResultsGate } from "@/components/case/results-gate";
import { PageIntro } from "@/components/layout/page-intro";
import { Legend } from "@/components/medical/legend";
import { ReportView } from "@/components/report/report-view";
import { buttonVariants } from "@/components/ui/button";
import { useAuth } from "@/features/auth/auth-context";
import { useCaseReport, useReport } from "@/features/case/hooks";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

/**
 * The report is shown on this page only. There is no file to download and printing is switched off (see
 * globals.css); the page carries a light watermark with the viewer's name and the case id.
 */
export default function ReportPage() {
  const { caseId } = useParams<{ caseId: string }>();
  const { user } = useAuth();
  const report = useReport(caseId);
  const caseReport = useCaseReport(caseId);
  const [view, setView] = useState<"case" | "full">("case");
  const hasCase = !!caseReport.data && !caseReport.data.blocked;
  return (
    <>
      <PageIntro title={t("report.title")}>
        {report.data ? t("report.generated", { date: formatDate(report.data.generatedAt), run: report.data.runId }) : "A plain-language summary of your case."}
      </PageIntro>

      <ResultsGate query={report} caseId={caseId}>
        {(r) => (
          <div className="space-y-10">
            {hasCase && (
              <div role="tablist" aria-label="Report version" className="no-print inline-flex rounded-lg border p-0.5">
                {(
                  [
                    ["case", "Case report"],
                    ["full", "Full AI review"],
                  ] as const
                ).map(([key, name]) => (
                  <button
                    key={key}
                    role="tab"
                    type="button"
                    aria-selected={view === key}
                    onClick={() => setView(key)}
                    className={cn("min-h-9 rounded-md px-3 text-sm font-medium", view === key ? "bg-primary text-primary-foreground" : "hover:bg-muted")}
                  >
                    {name}
                  </button>
                ))}
              </div>
            )}
            {hasCase && view === "case" && caseReport.data ? (
              <CaseReportView report={caseReport.data} caseId={caseId} viewerName={user?.displayName || user?.email || undefined} />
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
