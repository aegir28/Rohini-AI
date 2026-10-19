"use client";

import { useEffect, useId, useState } from "react";
import { ChevronDown } from "lucide-react";
import type { PatientReport } from "@/domain/types";
import { tk } from "@/i18n";
import { cn } from "@/lib/utils";
import { VisualSummary } from "@/components/visuals/visual-summary";
import { SectionRenderer } from "./section-renderer";

/**
 * The report has 12 fixed sections on the wire (the stable contract). People see FIVE short parts, in this order, then
 * one closed "how this report was made" group:
 *   A what Agent Jenny found, B what needs attention and why, C the medication review, D what remains unclear,
 *   E what to discuss next (the few questions for the treating doctor and for a second-opinion doctor).
 * Section numbers each group draws from:
 */
export const REPORT_GROUPS: { key: string; sections: number[]; open?: boolean }[] = [
  { key: "reportGroup.1", sections: [1, 2, 4], open: true },
  { key: "reportGroup.2", sections: [8], open: true },
  { key: "reportGroup.3", sections: [3], open: true },
  { key: "reportGroup.4", sections: [5], open: true },
  { key: "reportGroup.5", sections: [9, 10], open: true },
  { key: "reportGroup.6", sections: [6, 7, 11, 12] },
];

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
          This report is marked for review: some of its wording is harder to read than we aim for. Please go through it with a person before you rely on it.
        </p>
      )}
      <VisualSummary report={report} caseId={caseId} />
      <div className="no-print mb-2 flex justify-end">
        <button
          type="button"
          onClick={() => setOpen(Object.fromEntries(REPORT_GROUPS.map((g) => [g.key, !allOpen])))}
          className="text-sm font-medium text-primary underline-offset-4 hover:underline"
        >
          {allOpen ? "Collapse all" : "Expand all"}
        </button>
      </div>
      <div className="divide-y border-y">
        {REPORT_GROUPS.map((g, i) => {
          const sections = g.sections.map((n) => report.sections.find((s) => s.number === n)).filter((s) => !!s);
          if (!sections.length) return null;
          const isOpen = !!open[g.key];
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
                  <span className="flex-1 font-heading text-2xl text-ink">{tk(g.key)}</span>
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
