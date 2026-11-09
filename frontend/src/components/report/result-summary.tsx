"use client";

import { Download, Share2 } from "lucide-react";
import type { PatientReport } from "@/domain/types";
import { Button, buttonVariants } from "@/components/ui/button";
import { ReanalyseButton } from "@/components/report/reanalyse";
import { PrintLink } from "@/components/report/print-link";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";
import { TopQuestions } from "./top-questions";

/** One plain sentence: the start of "your case summary" (section 1). Nothing is shown when the report has none. */
function summaryText(report: PatientReport): string {
  const items = report.sections.find((s) => s.number === 1)?.items ?? [];
  return items.filter((i) => i.kind !== "template").slice(0, 1).map((i) => i.text.trim()).join(" ");
}

/**
 * The top of the Result screen: a short summary, the top questions for the doctor, and one big Download button
 * (Share sits beside it). Everything else on the screen is below this and optional.
 */
export function ResultSummary({ report, caseId }: { report: PatientReport | null; caseId: string }) {
  const share = async () => {
    const data = { title: t("rs.shareTitle"), text: t("rs.shareText"), url: window.location.href };
    if (navigator.share) await navigator.share(data).catch(() => undefined);
    else await navigator.clipboard?.writeText(window.location.href).catch(() => undefined);
  };
  const summary = report ? summaryText(report) : "";
  return (
    <div className="space-y-5" data-testid="result-summary">
      {summary && <p className="text-lg leading-relaxed text-ink">{summary}</p>}
      {report && <TopQuestions report={report} />}
      <div className="no-print flex flex-wrap gap-3">
        <PrintLink caseId={caseId} testId="result-share" className={cn(buttonVariants({ size: "lg" }), "h-14 flex-1 rounded-2xl px-8 text-base sm:flex-none")}>
          <Download aria-hidden data-icon="inline-start" /> {t("rs.download")}
        </PrintLink>
        <Button type="button" size="lg" variant="outline" onClick={share} className="h-14 rounded-2xl px-6 text-base">
          <Share2 aria-hidden data-icon="inline-start" /> {t("sticky.share")}
        </Button>
        <ReanalyseButton caseId={caseId} size="lg" className="h-14 rounded-2xl px-6 text-base" />
      </div>
    </div>
  );
}
