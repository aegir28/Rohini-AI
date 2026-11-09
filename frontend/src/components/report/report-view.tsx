"use client";

import { useEffect, useId, useState } from "react";
import { ChevronDown } from "lucide-react";
import type { PatientReport, ReportSection } from "@/domain/types";
import { tk, t } from "@/i18n";
import { cn } from "@/lib/utils";
import { VisualSummary } from "@/components/visuals/visual-summary";
import { SectionRenderer } from "./section-renderer";

/**
 * The report has 12 fixed sections on the wire (the stable contract). People see FIVE short parts, in this order, then
 * one closed "how this report was made" group:
 *   A what Rohini AI found, B what needs attention and why, C the medication review, D what remains unclear,
 *   E what to discuss next (the few questions for the treating doctor and for a second-opinion doctor).
 * Section numbers each group draws from:
 */
export const REPORT_GROUPS: { key: string; sections: number[]; open?: boolean }[] = [
  { key: "reportGroup.1", sections: [1, 2, 4], open: true },
  { key: "reportGroup.2", sections: [8] },
  { key: "reportGroup.3", sections: [3] },
  { key: "reportGroup.4", sections: [5] },
  { key: "reportGroup.5", sections: [9, 10], open: true },
  { key: "reportGroup.6", sections: [6, 7, 11, 12] },
];

/** Real findings in a group (fixed template lines are not counted), and the first one as a one-line summary. */
function groupPreview(sections: ReportSection[]) {
  const items = sections.flatMap((s) => s.items).filter((i) => i.kind !== "template" && i.meta?.role !== "second_opinion_brief");
  const first = items[0]?.text?.trim() ?? "";
  return { count: items.length, summary: first.length > 110 ? `${first.slice(0, 107).trimEnd()}…` : first };
}

/** The first few questions for the treating doctor, kept in view above the report. */
function TopQuestions({ report }: { report: PatientReport }) {
  const [shown, setShown] = useState(true);
  const questions = (report.sections.find((s) => s.number === 9)?.items ?? [])
    .filter((i) => i.kind !== "template" && i.meta?.role !== "second_opinion_brief")
    .slice(0, 3);
  if (!questions.length) return null;
  return (
    <aside
      aria-label={t("rv.topQuestions")}
      data-testid="top-questions"
      className="no-print sticky top-[7.5rem] z-10 mb-4 rounded-2xl border bg-background/95 p-4 shadow-sm backdrop-blur"
    >
      <div className="flex items-center gap-3">
        <h2 className="flex-1 font-heading text-lg text-ink">{t("rv.topQuestions")}</h2>
        <button type="button" aria-expanded={shown} onClick={() => setShown((v) => !v)} className="text-sm font-medium text-primary underline-offset-4 hover:underline">
          {shown ? t("rv.hide") : t("rv.show")}
        </button>
      </div>
      {shown && (
        <ol className="mt-2 space-y-1.5">
          {questions.map((q, i) => (
            <li key={q.id ?? i} className="flex gap-3 text-[0.95rem] leading-snug">
              <span aria-hidden className="grid size-6 shrink-0 place-items-center rounded-full bg-secondary text-xs text-secondary-foreground">{i + 1}</span>
              <span className="line-clamp-2">{q.text}</span>
            </li>
          ))}
        </ol>
      )}
    </aside>
  );
}

export function ReportView({ report, caseId }: { report: PatientReport; caseId: string }) {
  const baseId = useId();
  const [open, setOpen] = useState<Record<string, boolean>>(() => Object.fromEntries(REPORT_GROUPS.map((g) => [g.key, !!g.open])));
  const allOpen = REPORT_GROUPS.every((g) => open[g.key]);

  // Printing always shows every section, then restores what was open.
  useEffect(() => {
    let saved: Record<string, boolean> | null = null;
    const before = () => {
      setOpen((cur) => {
        saved = cur;
        return Object.fromEntries(REPORT_GROUPS.map((g) => [g.key, true]));
      });
    };
    const after = () => saved && setOpen(saved);
    window.addEventListener("beforeprint", before);
    window.addEventListener("afterprint", after);
    return () => {
      window.removeEventListener("beforeprint", before);
      window.removeEventListener("afterprint", after);
    };
  }, []);

  return (
    <div>
      {report.review_status === "needs_review" && (
        <p role="note" data-testid="report-needs-review" className="mb-3 rounded-md border border-watch/50 bg-uncertain-soft p-3 text-sm text-foreground">
          {t("rv.needsReview")}
        </p>
      )}
      <TopQuestions report={report} />
      <VisualSummary report={report} caseId={caseId} />
      <div className="no-print mb-2 flex justify-end">
        <button
          type="button"
          onClick={() => setOpen(Object.fromEntries(REPORT_GROUPS.map((g) => [g.key, !allOpen])))}
          className="text-sm font-medium text-primary underline-offset-4 hover:underline"
        >
          {allOpen ? t("rv.collapse") : t("rv.expand")}
        </button>
      </div>
      <div className="divide-y border-y">
        {REPORT_GROUPS.map((g, i) => {
          const sections = g.sections.map((n) => report.sections.find((s) => s.number === n)).filter((s) => !!s);
          if (!sections.length) return null;
          const isOpen = !!open[g.key];
          const { count, summary } = groupPreview(sections as ReportSection[]);
          const panelId = `${baseId}-p${i}`;
          return (
            <section key={g.key} aria-label={tk(g.key)}>
              <h2>
                <button
                  type="button"
                  aria-expanded={isOpen}
                  aria-controls={panelId}
                  onClick={() => setOpen((cur) => ({ ...cur, [g.key]: !cur[g.key] }))}
                  className="flex w-full items-center gap-4 py-5 text-left"
                >
                  <span className="min-w-0 flex-1">
                    <span className="block font-heading text-2xl text-ink">{tk(g.key)}</span>
                    {!isOpen && summary && <span className="mt-1 block truncate text-sm font-normal text-muted-foreground">{summary}</span>}
                  </span>
                  {count > 0 && (
                    <span data-testid="group-count" className="rounded-full bg-secondary px-2.5 py-0.5 text-sm text-secondary-foreground">{count}</span>
                  )}
                  <ChevronDown aria-hidden className={cn("size-5 shrink-0 text-muted-foreground transition-transform", isOpen && "rotate-180")} />
                </button>
              </h2>
              <div id={panelId} hidden={!isOpen} className="report-group-body space-y-10 pb-9">
                {sections.map((s) => (
                  <SectionRenderer key={s.number} section={s} caseId={caseId} heading={sections.length > 1 ? "sub" : "none"} />
                ))}
              </div>
            </section>
          );
        })}
      </div>
    </div>
  );
}
