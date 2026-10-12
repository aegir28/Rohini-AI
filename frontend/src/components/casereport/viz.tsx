"use client";

import type { CaseItem, VizSpec } from "@/domain/case-report";
import { pick } from "@/domain/case-report";
import { useCaseReportCtx } from "./context";
import { MedGantt, RangeBullets, StackedBar, SymptomLine, TrendLine } from "./viz-charts";
import { CompareSlider, ImageViewer } from "./viz-images";
import { BodyMap, ConflictCards, StatusChecklist, SwimlaneTimeline } from "./viz-structure";

/** Every chart is a title, the one-sentence takeaway, the chart, and the same facts in words. */
export function VizFrame({ spec }: { spec: VizSpec }) {
  const { report, lang, level } = useCaseReportCtx();
  const alertText = (id: string): string => {
    const a = report.alerts.find((x: CaseItem) => (x.evidence as string[])[0] === id);
    return a ? pick(a.text, lang, level) : "";
  };
  let chart: React.ReactNode = null;
  switch (spec.type) {
    case "range_bullets":
      chart = <RangeBullets spec={spec} />;
      break;
    case "trend_line":
      chart = <TrendLine spec={spec} />;
      break;
    case "symptom_line":
      chart = <SymptomLine spec={spec} />;
      break;
    case "swimlane_timeline":
      chart = <SwimlaneTimeline spec={spec} />;
      break;
    case "med_gantt":
      chart = <MedGantt spec={spec} />;
      break;
    case "stacked_bar":
      chart = <StackedBar spec={spec} />;
      break;
    case "conflict_cards":
      chart = <ConflictCards spec={spec} texts={alertText} />;
      break;
    case "status_checklist":
      chart = <StatusChecklist spec={spec} />;
      break;
    case "body_map":
      chart = <BodyMap spec={spec} />;
      break;
    case "image_viewer":
      chart = <ImageViewer spec={spec} />;
      break;
    case "compare_slider":
      chart = <CompareSlider spec={spec} />;
      break;
  }
  return (
    <figure className="rounded-xl border bg-card p-4" data-testid={`viz-${spec.type}`}>
      <figcaption className="mb-3">
        <span className="block font-medium text-ink">{spec.title}</span>
        <span className="block text-sm text-muted-foreground">{spec.takeaway}</span>
      </figcaption>
      {chart}
      <details className="mt-3 text-xs text-muted-foreground">
        <summary className="cursor-pointer">Text version</summary>
        <p className="mt-1">{spec.alt_text}</p>
      </details>
    </figure>
  );
}

export function Visuals({ visuals }: { visuals: VizSpec[] }) {
  if (!visuals.length) return null;
  return (
    <div className="grid gap-4 md:grid-cols-2" data-testid="case-visuals">
      {visuals.map((v) => (
        <div key={v.viz_id} className={v.type === "swimlane_timeline" || v.type === "conflict_cards" ? "md:col-span-2" : undefined}>
          <VizFrame spec={v} />
        </div>
      ))}
    </div>
  );
}
