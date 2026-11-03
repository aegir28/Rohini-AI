"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { EvidenceReview } from "@/components/case/evidence-review";
import { ResultsGate } from "@/components/case/results-gate";
import { Dashboard } from "@/components/dashboard/dashboard";
import { PageIntro } from "@/components/layout/page-intro";
import { Legend } from "@/components/medical/legend";
import { LoadingState } from "@/components/medical/states";
import { ReanalyseButton } from "@/components/report/reanalyse";
import { ReportErrorButton } from "@/components/report/report-error-button";
import { ReportMenu } from "@/components/report/report-menu";
import { StickyActions } from "@/components/report/sticky-actions";
import { ReportView } from "@/components/report/report-view";
import { VersionBar } from "@/components/report/version-bar";
import { buttonVariants } from "@/components/ui/button";
import { useAuth } from "@/features/auth/auth-context";
import { useCaseReport, useDocuments, useReport, useRunCaseReport } from "@/features/case/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";
import { caseHref } from "@/lib/case-routes";
import { useCaseId } from "@/lib/case-routes";

/**
 * The report is a dashboard. The simple view shows results and outcomes; the checks are behind one toggle. A small menu
 * downloads the report (the print view, saved as a PDF), and printing works normally. Runs made before the dashboard existed have no dashboard data
 * and keep the earlier written report. Older versions (v1, v2 ...) are read by run id; the newest is the default.
 */
export default function ReportPage() {
  const caseId = useCaseId();
  const { user } = useAuth();
  const [pickedRun, setPickedRun] = useState<string | null>(null);
  const report = useReport(caseId);
  const documents = useDocuments(caseId);
  const hasPrescription = (documents.data ?? []).some((d) => d.type === "prescription");
  const caseReport = useCaseReport(caseId);
  const older = useRunCaseReport(pickedRun ?? undefined, pickedRun !== null);
  const shown = pickedRun ? older.data : caseReport.data;
  const dashboard = shown && !shown.blocked ? shown : null;
  const body = (r: NonNullable<typeof report.data> | null) => (
    <div className="space-y-10">
      <div className="no-print flex flex-wrap gap-2">
        <ReanalyseButton caseId={caseId} />
        <ReportErrorButton caseId={caseId} runId={pickedRun ?? undefined} />
        <ReportMenu caseId={caseId} runId={pickedRun} />
      </div>
      <VersionBar caseId={caseId} selected={pickedRun} onSelect={setPickedRun} />
      <nav aria-label={t("reportpage.sections")} className="no-print flex flex-wrap gap-2 border-y py-3 text-sm">
        <a href="#analysis" className="rounded-full border px-3 py-1.5 hover:bg-accent">{t("tab.analysis")}</a>
        <a href="#questions" className="rounded-full border px-3 py-1.5 hover:bg-accent">{t("tab.questions")}</a>
        <a href="#second-opinion" className="rounded-full border px-3 py-1.5 hover:bg-accent">{t("tab.secondOpinion")}</a>
      </nav>
      {dashboard ? (
        <section id="analysis" aria-labelledby="analysis-heading" className="scroll-mt-28">
          <h2 id="analysis-heading" className="sr-only">{t("reportpage.analysisAndReport")}</h2>
          <Dashboard report={dashboard} caseId={caseId} viewerName={user?.displayName || user?.email || undefined} />
        </section>
      ) : r ? (
        <section id="analysis" aria-labelledby="analysis-heading" className="scroll-mt-28">
          <h2 id="analysis-heading" className="sr-only">{t("reportpage.analysisAndReport")}</h2>
          <ReportView report={r} caseId={caseId} />
          <Legend />
        </section>
      ) : null}
      {hasPrescription && (
        <section id="prescription-evidence" aria-label={t("reportpage.prescription")} className="no-print scroll-mt-28 border-t pt-10">
          <EvidenceReview caseId={caseId} />
        </section>
      )}
      <section id="questions" aria-labelledby="questions-heading" className="no-print scroll-mt-28 border-t pt-10">
        <h2 id="questions-heading" className="sr-only">{t("reportpage.qForDoctors")}</h2>
        <Link href={caseHref(caseId, "/questions")} className={cn(buttonVariants({ size: "lg" }), "h-14 rounded-2xl px-8 text-base")}>
          {t("reportpage.seeQ")} <ArrowRight aria-hidden data-icon="inline-end" />
        </Link>
      </section>
      <section id="second-opinion" aria-labelledby="second-opinion-heading" className="no-print scroll-mt-28 border-t pt-10">
        <h2 id="second-opinion-heading" className="text-xl font-semibold">{t("tab.secondOpinion")}</h2>
        <p className="mt-2 text-muted-foreground">{t("reportpage.soBody")}</p>
        <Link href={caseHref(caseId, "/second-opinion")} className={cn(buttonVariants({ variant: "outline" }), "mt-4")}>
          {t("reportpage.addSo")} <ArrowRight aria-hidden data-icon="inline-end" />
        </Link>
      </section>
      <StickyActions caseId={caseId} />
    </div>
  );
  return (
    <>
      <PageIntro title={t("report.title")}>{t("reportpage.simple")}</PageIntro>
      {/* The dashboard (case_report) is the report. A run that ended at its deadline can have it without the older
          written report, so the dashboard alone is enough to show the page; the written report is only the fallback
          for runs made before the dashboard existed. */}
      {dashboard ? (
        body(report.data ?? null)
      ) : caseReport.status === "loading" && !pickedRun ? (
        <LoadingState rows={3} />
      ) : (
        <ResultsGate query={report} caseId={caseId}>
          {(r) => body(r)}
        </ResultsGate>
      )}
    </>
  );
}
