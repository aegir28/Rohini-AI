"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { EvidenceReview } from "@/components/case/evidence-review";
import { ResultsGate } from "@/components/case/results-gate";
import { Dashboard, UrgentBanner } from "@/components/dashboard/dashboard";
import { BRAND } from "@/config/brand";
import { Legend } from "@/components/medical/legend";
import { LoadingState } from "@/components/medical/states";
import { DoctorLinkPanel } from "@/components/report/doctor-link-panel";
import { DoctorReviewLine } from "@/components/report/doctor-review-line";
import { ReportErrorButton } from "@/components/report/report-error-button";
import { ResultSummary, ResultTools } from "@/components/report/result-summary";
import { QuestionsPanel } from "@/components/case/questions-panel";
import { SecondOpinionBrief } from "@/components/medical/second-opinion-brief";
import { DisclaimerNote } from "@/components/layout/disclaimer-bar";
import { ReportView } from "@/components/report/report-view";
import { VersionBar } from "@/components/report/version-bar";
import { buttonVariants } from "@/components/ui/button";
import { useAuth } from "@/features/auth/auth-context";
import { useCaseReport, useDocuments, useReport, useReportVersions, useRunCaseReport } from "@/features/case/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";
import { caseHref } from "@/lib/case-routes";
import { useCanShareLink } from "@/lib/use-share-origin";
import { useCaseId } from "@/lib/case-routes";

/**
 * The Result screen: one page with a short summary, the top questions and ONE "Book another doctor" button; then, behind one closed
 * "More details" (all optional): Share, Listen, Re-analyse, every question, "Share with a doctor", the full report and a "How we got this" link to the analysis.
 * Old addresses (/questions, /second-opinion, /analysis) still work. The report was a dashboard. The simple view shows results and outcomes; the checks are behind one toggle.
 * There is no download or PDF button. Runs made before the dashboard existed have no dashboard data
 * and keep the earlier written report. Older versions (v1, v2 ...) are read by run id; the newest is the default.
 */
export default function ReportPage() {
  const caseId = useCaseId();
  const canShareLink = useCanShareLink();
  const { user } = useAuth();
  const [pickedRun, setPickedRun] = useState<string | null>(null);
  // Printing opens the full report so the printed page always has everything.
  const [printing, setPrinting] = useState(false);
  useEffect(() => {
    const on = () => setPrinting(true);
    const off = () => setPrinting(false);
    window.addEventListener("beforeprint", on);
    window.addEventListener("afterprint", off);
    return () => { window.removeEventListener("beforeprint", on); window.removeEventListener("afterprint", off); };
  }, []);
  const report = useReport(caseId);
  const documents = useDocuments(caseId);
  const hasPrescription = (documents.data ?? []).some((d) => d.type === "prescription");
  const caseReport = useCaseReport(caseId);
  const older = useRunCaseReport(pickedRun ?? undefined, pickedRun !== null);
  const versions = useReportVersions(caseId);
  const currentRunId = versions.data?.length ? versions.data[versions.data.length - 1].runId : undefined;
  const shown = pickedRun ? older.data : caseReport.data;
  const dashboard = shown && !shown.blocked ? shown : null;
  const body = (r: NonNullable<typeof report.data> | null) => {
    const brief = r?.sections.find((s) => s.number === 10)?.items.find((i) => i.meta?.role === "second_opinion_brief");
    return (
      <div className="space-y-10">
        {dashboard && <UrgentBanner report={dashboard} />}
        <ResultSummary report={r} caseId={caseId} caseReport={dashboard} runId={currentRunId} />

        <details className="no-print group/more rounded-2xl border bg-card" data-testid="more-details">
          <summary className="cursor-pointer list-none px-5 py-4 font-heading text-xl text-ink">{t("rs.moreDetails")}</summary>
          <div className="space-y-10 px-5 pb-6">

        <ResultTools report={r} caseId={caseId} caseReport={dashboard} />

        <section id="questions" aria-labelledby="questions-heading" className="no-print scroll-mt-28 border-t pt-8">
          <details>
            <summary id="questions-heading" className="cursor-pointer font-heading text-xl text-ink">{t("rs.allQuestions")}</summary>
            <div className="mt-5"><QuestionsPanel caseId={caseId} /></div>
          </details>
        </section>

        <section id="second-opinion" aria-labelledby="second-opinion-heading" className="no-print scroll-mt-28 space-y-3 border-t pt-8">
          <h2 id="second-opinion-heading" className="font-heading text-xl text-ink">{t("rs.shareWithDoctor")}</h2>
          <p className="text-muted-foreground">{t("rs.shareWithDoctorBody")}</p>
          {brief && <SecondOpinionBrief item={brief} />}
          <Link href={caseHref(caseId, "/second-opinion")} className={cn(buttonVariants({ variant: "outline" }))}>
            {t("rs.compareOpinion")} <ArrowRight aria-hidden data-icon="inline-end" />
          </Link>
        </section>

        {canShareLink && (
          <section id="doctor-link" aria-labelledby="doctor-link-heading" className="no-print scroll-mt-28 space-y-3 border-t pt-8">
            <h2 id="doctor-link-heading" className="font-heading text-xl text-ink">{t("dl.title")}</h2>
            <p className="text-muted-foreground">{t("dl.body")}</p>
            <DoctorLinkPanel caseId={caseId} runId={currentRunId} />
          </section>
        )}

        <DoctorReviewLine caseId={caseId} />

        <section id="analysis" aria-labelledby="analysis-heading" className="scroll-mt-28 border-t pt-8">
          <details open={printing}>
            <summary id="analysis-heading" className="cursor-pointer font-heading text-xl text-ink">{t("rs.fullReport")}</summary>
            <div className="mt-6 space-y-8">
              <div className="no-print flex flex-wrap gap-2">
                <ReportErrorButton caseId={caseId} runId={pickedRun ?? undefined} />
              </div>
              <VersionBar caseId={caseId} selected={pickedRun} onSelect={setPickedRun} />
              {dashboard ? (
                <Dashboard hideQuestions hideUrgent report={dashboard} caseId={caseId} viewerName={user?.displayName || user?.email || undefined} />
              ) : r ? (
                <>
                  <ReportView report={r} caseId={caseId} hideQuestions />
                  <Legend />
                </>
              ) : null}
              {hasPrescription && (
                <section id="prescription-evidence" aria-label={t("reportpage.prescription")} className="no-print scroll-mt-28 border-t pt-8">
                  <EvidenceReview caseId={caseId} />
                </section>
              )}
            </div>
          </details>
          <p className="no-print mt-4">
            <Link href={caseHref(caseId, "/analysis")} className="text-sm font-medium text-primary underline underline-offset-4">{t("rs.howWeGotThis")}</Link>
          </p>
        </section>

          </div>
        </details>

        <DisclaimerNote />
      </div>
    );
  };
  return (
    <>
      <title>{`${t("rs.title")} · ${BRAND.name}`}</title>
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
