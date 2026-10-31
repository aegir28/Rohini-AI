"use client";

import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { PrintableReport } from "@/components/report/printable-report";
import { LoadingState } from "@/components/medical/states";
import { useCase, useCaseReport, useReportVersions, useRunCaseReport } from "@/features/case/hooks";
import { api } from "@/lib/api";
import type { AdminFullAnalysis } from "@/lib/api/types";
import { useCaseId } from "@/lib/case-routes";

/**
 * The printable page behind "Download report": the simple view on the light theme. It logs the download (case, version,
 * person, time), then opens the browser's print dialog, where "Save as PDF" makes the file. `?full=1` is the
 * administrator's full analysis (the server answers 404 to anyone else); `?run=` is an older version.
 */
export default function PrintPage() {
  const caseId = useCaseId();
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
    const id = window.setTimeout(() => window.print(), 400);
    return () => window.clearTimeout(id);
  }, [ready, caseId, current?.runId, current?.version, wantFull, full]);

  if (!report || report.blocked) return <LoadingState rows={3} />;
  const name = meta.data?.title || meta.data?.code || "Your case";
  return (
    <>
      <p className="no-print mb-4 text-sm text-muted-foreground">Choose “Save as PDF” in the print window. {fullError && "The full analysis is not available for this account."}</p>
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
