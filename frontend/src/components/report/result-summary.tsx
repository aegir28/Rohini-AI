"use client";

import { Share2 } from "lucide-react";
import type { PatientReport } from "@/domain/types";
import type { CaseReport } from "@/domain/case-report";
import { Button } from "@/components/ui/button";
import { BookDoctorButton } from "@/components/report/book-doctor-button";
import { ReanalyseButton } from "@/components/report/reanalyse";
import { t } from "@/i18n";
import { ListenButton } from "./listen-button";
import { TopQuestions, topQuestions } from "./top-questions";
import { buildOverview } from "./overview";

/** One plain sentence: the start of "your case summary" (section 1). Nothing is shown when the report has none. */
function summaryText(report: PatientReport): string {
  const items = report.sections.find((s) => s.number === 1)?.items ?? [];
  return items.filter((i) => i.kind !== "template").slice(0, 1).map((i) => i.text.trim()).join(" ");
}

type Props = { report: PatientReport | null; caseId: string; caseReport?: CaseReport | null; runId?: string | null };

function useSpoken({ report, caseReport }: Pick<Props, "report" | "caseReport">) {
  const lang = caseReport?.lang ?? "en";
  const overview = buildOverview(caseReport ?? null, report ? summaryText(report) : "", lang);
  // What "Listen" reads: exactly what the short result shows, then the questions for the doctor.
  const questions = report ? topQuestions(report).map((q) => q.text) : [];
  const spoken = [...overview, ...(questions.length ? [t("rv.topQuestions"), ...questions] : [])];
  return { lang, overview, spoken };
}

/**
 * The Result screen, and nothing else: a short summary, the top questions for the doctor, and ONE button, "Book another
 * doctor". Share, Listen and Re-analyse are in `ResultTools`, which the page puts behind "More details".
 */
export function ResultSummary({ report, caseId, caseReport, runId }: Props) {
  const { lang, overview } = useSpoken({ report, caseReport });
  return (
    <div className="space-y-5" data-testid="result-summary">
      {overview.length > 0 && (
        <ul className="space-y-3 text-lg leading-snug text-ink" data-testid="result-overview">
          {overview.map((line, i) => (
            <li key={i} className="flex gap-3">
              <span aria-hidden className="mt-2.5 size-2 shrink-0 rounded-full bg-primary" />
              <span>{line}</span>
            </li>
          ))}
        </ul>
      )}
      {report && <TopQuestions report={report} />}
      <div className="no-print">
        <BookDoctorButton caseId={caseId} runId={runId} lang={lang} />
      </div>
    </div>
  );
}

/** Share, Listen and Re-analyse. Not on the main result screen: they live behind "More details". */
export function ResultTools({ report, caseId, caseReport }: Props) {
  const { lang, spoken } = useSpoken({ report, caseReport });
  const share = async () => {
    const data = { title: t("rs.shareTitle"), text: t("rs.shareText"), url: window.location.href };
    if (navigator.share) await navigator.share(data).catch(() => undefined);
    else await navigator.clipboard?.writeText(window.location.href).catch(() => undefined);
  };
  return (
    <div className="no-print flex flex-wrap gap-3" data-testid="result-tools">
      <Button type="button" variant="outline" size="lg" onClick={share} className="h-14 flex-1 rounded-2xl px-8 text-base sm:flex-none">
        <Share2 aria-hidden data-icon="inline-start" /> {t("sticky.share")}
      </Button>
      <ListenButton lines={spoken} lang={lang} />
      <ReanalyseButton caseId={caseId} size="lg" className="h-14 rounded-2xl px-6 text-base" />
    </div>
  );
}
