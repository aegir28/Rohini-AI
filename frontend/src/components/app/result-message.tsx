"use client";

import { LoadingState } from "@/components/medical/states";
import { FindingLabelPill } from "@/components/app/finding-label";
import { EMERGENCY_NUMBERS } from "@/config/brand";
import { ta } from "@/i18n/app-text";
import { ResultSummary } from "@/components/report/result-summary";
import { pick, type Lang } from "@/domain/case-report";
import { DisclaimerNote } from "@/components/layout/disclaimer-bar";
import { useCaseReport, useReport } from "@/features/case/hooks";

/** The urgent note, only when the report has one. Always first, with 112 / 108. */
export function UrgentNote({ text, lang }: { text: string | null; lang: Lang }) {
  return (
    <section role="alert" aria-label={ta("label.urgent", {}, lang)} data-testid="urgent-note" className="space-y-3 rounded-xl border-2 border-urgent/40 bg-urgent-soft p-4">
      <FindingLabelPill label="urgent" lang={lang} />
      {text && <p className="text-base">{text}</p>}
      <p className="text-base font-medium">
        {EMERGENCY_NUMBERS.map((n, i) => (
          <span key={n}>
            {i > 0 && " / "}
            <a href={`tel:${n}`} className="underline underline-offset-4">{n}</a>
          </span>
        ))}
        {" · "}
        {ta("safety.call", {}, lang)}
      </p>
    </section>
  );
}

/**
 * The finished review as one message in the case thread: the urgent note (only when there is one), the result in a few
 * plain lines, and the top questions for the doctor. The same two things as the Result screen, and nothing else.
 */
export function ResultMessage({ caseId, lang }: { caseId: string; lang: Lang }) {
  const report = useReport(caseId);
  const caseReport = useCaseReport(caseId);
  if (report.status === "loading" && caseReport.status === "loading") return <LoadingState rows={3} />;
  const dashboard = caseReport.data && !caseReport.data.blocked ? caseReport.data : null;
  const urgent = dashboard?.urgent;
  const urgentText = urgent?.show && urgent.text ? pick(urgent.text, lang) : null;
  return (
    <div className="space-y-5" data-testid="result-message">
      {urgent?.show && <UrgentNote text={urgentText} lang={lang} />}
      <ResultSummary report={report.data ?? null} caseReport={dashboard} />
      <DisclaimerNote />
    </div>
  );
}
