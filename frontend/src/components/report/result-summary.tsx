"use client";

import type { PatientReport } from "@/domain/types";
import type { CaseReport } from "@/domain/case-report";
import { TopQuestions } from "./top-questions";
import { buildOverview } from "./overview";

/** One plain sentence: the start of "your case summary" (section 1). Nothing is shown when the report has none. */
function summaryText(report: PatientReport): string {
  const items = report.sections.find((s) => s.number === 1)?.items ?? [];
  return items.filter((i) => i.kind !== "template").slice(0, 1).map((i) => i.text.trim()).join(" ");
}

/**
 * The top of the Result screen: the result in a few plain lines and the top questions for the doctor. Nothing else.
 */
export function ResultSummary({ report, caseReport }: { report: PatientReport | null; caseReport?: CaseReport | null }) {
  const overview = buildOverview(caseReport ?? null, report ? summaryText(report) : "", caseReport?.lang ?? "en");
  return (
    <div className="space-y-6" data-testid="result-summary">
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
    </div>
  );
}
