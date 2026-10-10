"use client";

import type { ReactNode } from "react";
import type { PatientReport } from "@/domain/types";
import { useDocuments, useTimeline } from "@/features/case/hooks";
import { buildDocumentRows } from "@/lib/visuals/documents";
import { buildEvidenceCards } from "@/lib/visuals/evidence-cards";
import { chooseIllustrations } from "@/lib/visuals/illustration";
import { buildLabSeries } from "@/lib/visuals/labs";
import { buildNextSteps } from "@/lib/visuals/next-steps";
import { buildReviewStatus } from "@/lib/visuals/review-status";
import { buildTimelineModel } from "@/lib/visuals/timeline";
import { BodyIllustrations } from "./body-illustration";
import { DocumentStatusPanel } from "./document-status";
import { EvidenceCards } from "./evidence-cards";
import { LabSingles, LabTrendChart } from "./lab-trend-chart";
import { NextStepsPanel } from "./next-steps-panel";
import { ReviewStatusChart } from "./review-status-chart";
import { JourneyTimelineStrip } from "./timeline-strip";

function Panel({ title, children, open }: { title: string; children: ReactNode; open?: boolean }) {
  return (
    <details open={open} className="rounded-xl border p-4">
      <summary className="cursor-pointer font-medium">{title}</summary>
      <div className="mt-3 space-y-4">{children}</div>
    </details>
  );
}

const REPORT_TEXT_SECTIONS = new Set([1, 2, 4, 6]);

/**
 * Charts and pictures built from the finished report and the case's timeline and files. A panel appears only when the
 * data for it exists; nothing is drawn from a default or demo value.
 */
export function VisualSummary({ report, caseId }: { report: PatientReport; caseId: string }) {
  const timeline = useTimeline(caseId);
  const documents = useDocuments(caseId);
  const labs = buildLabSeries(report);
  const charts = labs.filter((s) => s.chartable);
  const review = buildReviewStatus(report);
  const cards = buildEvidenceCards(report);
  const steps = buildNextSteps(report);
  const texts = report.sections
    .filter((s) => REPORT_TEXT_SECTIONS.has(s.number))
    .flatMap((s) => s.items.filter((i) => i.kind !== "template").map((i) => i.text));
  const illustrations = chooseIllustrations(texts);
  const timelineModel = timeline.data ? buildTimelineModel(timeline.data) : null;
  const docRows = documents.data ? buildDocumentRows(documents.data) : [];
  const hasAny =
    charts.length > 0 || labs.length > 0 || review.outcomes || review.stances || cards.length > 0 || steps.questions.length > 0 ||
    steps.warnings.length > 0 || illustrations.length > 0 || (timelineModel?.points.length ?? 0) > 1 || docRows.length > 0;
  if (!hasAny) return null;
  return (
    <section aria-label="Charts and pictures" className="mb-6 space-y-3" data-testid="visual-summary">
      <h2 className="font-heading text-2xl text-ink">Charts and pictures</h2>
      <p className="text-sm text-muted-foreground">Each picture is drawn from your own records and the reviews of them. Open one for more detail.</p>
      {(steps.warnings.length > 0 || steps.questions.length > 0) && (
        <Panel title="What to do next" open>
          <NextStepsPanel steps={steps} />
        </Panel>
      )}
      {timelineModel && timelineModel.points.length > 1 && (
        <Panel title="Your time line">
          <JourneyTimelineStrip model={timelineModel} />
        </Panel>
      )}
      {labs.length > 0 && (
        <Panel title="Test results over time">
          {charts.map((s) => <LabTrendChart key={s.key} series={s} />)}
          <LabSingles series={labs} />
        </Panel>
      )}
      {(review.outcomes || review.stances) && (
        <Panel title="How the reviews fit together">
          <ReviewStatusChart status={review} />
        </Panel>
      )}
      {cards.length > 0 && (
        <Panel title="The evidence behind key points">
          <EvidenceCards cards={cards} />
        </Panel>
      )}
      {docRows.length > 0 && (
        <Panel title="Your files and what was read">
          <DocumentStatusPanel rows={docRows} />
        </Panel>
      )}
      {illustrations.length > 0 && (
        <Panel title="Where in the body (educational picture)">
          <BodyIllustrations choices={illustrations} />
        </Panel>
      )}
    </section>
  );
}
