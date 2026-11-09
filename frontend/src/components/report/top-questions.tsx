"use client";

import type { PatientReport } from "@/domain/types";
import { t } from "@/i18n";

/** The first few questions for the treating doctor (section 9), in the person's own words. */
export function topQuestions(report: PatientReport, n = 3) {
  return (report.sections.find((s) => s.number === 9)?.items ?? [])
    .filter((i) => i.kind !== "template" && i.meta?.role !== "second_opinion_brief")
    .slice(0, n);
}

export function TopQuestions({ report }: { report: PatientReport }) {
  const questions = topQuestions(report);
  if (!questions.length) return null;
  return (
    <section aria-label={t("rv.topQuestions")} data-testid="top-questions" className="rounded-2xl border bg-card p-5">
      <h2 className="font-heading text-xl text-ink">{t("rv.topQuestions")}</h2>
      <ol className="mt-3 space-y-3">
        {questions.map((q, i) => (
          <li key={q.id ?? i} className="flex gap-3 text-[1.05rem] leading-snug">
            <span aria-hidden className="grid size-7 shrink-0 place-items-center rounded-full bg-secondary font-heading text-sm text-secondary-foreground">{i + 1}</span>
            <span>{q.text}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}
