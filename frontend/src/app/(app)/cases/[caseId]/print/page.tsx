"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { PrintableReport } from "@/components/report/printable-report";
import { LoadingState } from "@/components/medical/states";
import { useCase, useCaseReport, useReportVersions, useRunCaseReport } from "@/features/case/hooks";
import { api } from "@/lib/api";
import type { AdminFullAnalysis } from "@/lib/api/types";
import { IS_APP, caseHref, useCaseId } from "@/lib/case-routes";
import { nativePrint } from "@/lib/app/print";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { t } from "@/i18n";

/**
 * The printable page behind "Download report": the simple view on the light theme. It logs the download (case, version,
 * person, time), then opens the browser's print dialog, where "Save as PDF" makes the file. `?full=1` is the
 * administrator's full analysis (the server answers 404 to anyone else); `?run=` is an older version.
 */
export default function PrintPage() {
  const caseId = useCaseId();
  const uiLang = useUiLang();
  const params = useSearchParams();
  const wantFull = params.get("full") === "1";
  const pickedRun = params.get("run");
  const latest = useCaseReport(caseId);
  const older = useRunCaseReport(pickedRun ?? undefined, pickedRun !== null);
  const versions = useReportVersions(caseId);
  const meta = useCase(caseId);
  const [full, setFull] = useState<AdminFullAnalysis | null>(null);
  const [fullError, setFullError] = useState(false);
  const printed = useRef(false);
  const jobName = useRef("Rohini AI report");
  jobName.current = `Rohini AI report ${meta.data?.code ?? ""}`.trim();
  // The app hands the page to Android's print service (a real PDF to save or share); the website uses the browser's.
  const openPrintDialog = useCallback(() => {
    const native = nativePrint();
    if (native) native.printPage(jobName.current);
    else window.print();
  }, []);

  const report = pickedRun ? older.data : latest.data;
  const list = versions.data ?? [];
  const current = list.find((v) => v.runId === pickedRun) ?? list[list.length - 1];

  useEffect(() => {
    if (!wantFull || !current?.runId) return;
    api.getAdminFullAnalysis(current.runId).then(setFull).catch(() => setFullError(true));
  }, [wantFull, current?.runId]);

  const ready = !!report && !report.blocked && versions.status !== "loading" && (!wantFull || full !== null || fullError);
  useEffect(() => {
    if (!ready || printed.current) return;
    printed.current = true;
    api.logReportDownload(caseId, { runId: current?.runId, version: current?.version, kind: wantFull && full ? "full" : "user" }).catch(() => undefined);
    const id = window.setTimeout(() => openPrintDialog(), 400);
    return () => window.clearTimeout(id);
  }, [ready, caseId, current?.runId, current?.version, wantFull, full, openPrintDialog]);

  if (!report || report.blocked) return <LoadingState rows={3} />;
  const name = meta.data?.title || meta.data?.code || t("cards.yourCase");
  return (
    <>
      <div className="no-print mb-4 space-y-3">
        <p className="text-sm text-muted-foreground">{ta("print.choose", {}, uiLang)} {fullError && t("print.fullNA")}</p>
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={openPrintDialog} data-testid="print-again" className="inline-flex min-h-12 items-center rounded-full border border-border-strong bg-card px-5 text-base font-medium hover:bg-card-raised focus-visible:outline-2 focus-visible:outline-ring">
            {t("print.saveShare")}
          </button>
          {IS_APP && (
            <Link href={caseHref(caseId, "/report")} className="inline-flex min-h-12 items-center rounded-full border px-5 text-base font-medium hover:bg-card-raised">
              {t("print.back")}
            </Link>
          )}
        </div>
      </div>
      <PrintableReport
        report={report}
        caseName={name}
        version={current?.version ?? null}
        generatedOn={new Date().toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" })}
        full={wantFull ? full : null}
      />
    </>
  );
}
