"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { ArrowRight, FileDown, Printer } from "lucide-react";
import { ResultsGate } from "@/components/case/results-gate";
import { PageIntro } from "@/components/layout/page-intro";
import { Legend } from "@/components/medical/legend";
import { ReportView } from "@/components/report/report-view";
import { Button, buttonVariants } from "@/components/ui/button";
import { BRAND } from "@/config/brand";
import { useReport } from "@/features/case/hooks";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";
import { api } from "@/lib/api";
import { t } from "@/i18n";
import { effectiveApiMode } from "@/lib/environment";

/** The PDF is built by the backend, so the button exists only when the app talks to it (never in the offline demo mode). */
const PDF_AVAILABLE = effectiveApiMode() === "http";

export default function ReportPage() {
  const { caseId } = useParams<{ caseId: string }>();
  const report = useReport(caseId);
  const [pdfBusy, setPdfBusy] = useState(false);
  const [pdfNote, setPdfNote] = useState<string | null>(null);

  const downloadPdf = async (runId: string) => {
    setPdfBusy(true);
    setPdfNote(null);
    try {
      const blob = await api.downloadReportPdf(runId);
      if (!blob) {
        setPdfNote(t("report.pdfUnavailable"));
        return;
      }
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "sevoai-report.pdf";
      link.click();
      URL.revokeObjectURL(url);
    } catch {
      setPdfNote(t("report.pdfUnavailable"));
    } finally {
      setPdfBusy(false);
    }
  };

  return (
    <>
      {/* Print-only masthead */}
      <div className="print-only mb-4 border-b pb-3">
        <p className="font-heading text-xl">{BRAND.name} · {t("report.title")}</p>
        <p className="text-sm">Demo on fictional data. {t("disclaimer.short")}</p>
      </div>

      <PageIntro
        title={t("report.title")}
        action={
          report.data ? (
            <div className="flex flex-wrap items-center gap-2">
              {PDF_AVAILABLE && (
                <Button variant="outline" disabled={pdfBusy} onClick={() => void downloadPdf(report.data!.runId)}>
                  <FileDown aria-hidden data-icon="inline-start" /> {t("report.downloadPdf")}
                </Button>
              )}
              <Button variant="outline" onClick={() => window.print()}>
                <Printer aria-hidden data-icon="inline-start" /> {t("common.print")}
              </Button>
            </div>
          ) : undefined
        }
      >
        {report.data ? t("report.generated", { date: formatDate(report.data.generatedAt), run: report.data.runId }) : "A plain-language summary of your case."}
      </PageIntro>

      {pdfNote && (
        <p role="status" className="no-print mb-4 text-sm text-muted-foreground">
          {pdfNote}
        </p>
      )}

      <ResultsGate query={report} caseId={caseId}>
        {(r) => (
          <div className="space-y-10">
            <ReportView report={r} caseId={caseId} />
            <Legend />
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
