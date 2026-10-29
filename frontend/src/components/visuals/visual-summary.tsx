"use client";

import { useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import type { PatientReport } from "@/domain/types";
import { useDocuments, useTimeline } from "@/features/case/hooks";
import { afterStart } from "@/features/credits/hooks";
import { api } from "@/lib/api";
import { buildDocumentRows } from "@/lib/visuals/documents";
import { buildEvidenceCards } from "@/lib/visuals/evidence-cards";
import { buildKeyFindings } from "@/lib/visuals/key-findings";
import { buildMedication } from "@/lib/visuals/medication";
import { buildLabSeries } from "@/lib/visuals/labs";
import { buildNextSteps } from "@/lib/visuals/next-steps";
import { buildReviewStatus } from "@/lib/visuals/review-status";
import { buildTimelineModel } from "@/lib/visuals/timeline";
import { DocumentStatusPanel } from "./document-status";
import { EvidenceCards } from "./evidence-cards";
import { KeyFindingsBoard } from "./key-findings-board";
import { LabSingles, LabTrendChart } from "./lab-trend-chart";
import { MedicationStatus } from "./medication-status";
import { NextStepsPanel } from "./next-steps-panel";
import { ReviewStatusChart } from "./review-status-chart";
import { JourneyTimelineStrip } from "./timeline-strip";
import { caseHref } from "@/lib/case-routes";

function Panel({ title, children, open }: { title: string; children: ReactNode; open?: boolean }) {
  return (
    <details open={open} className="rounded-xl border p-4">
      <summary className="cursor-pointer font-medium">{title}</summary>
      <div className="mt-3 space-y-4">{children}</div>
    </details>
  );
}

/**
 * Charts and pictures built from the finished report and the case's timeline and files. A panel appears only when the
 * data for it exists; nothing is drawn from a default or demo value.
 */
export function VisualSummary({ report, caseId }: { report: PatientReport; caseId: string }) {
  const router = useRouter();
  const [retrying, setRetrying] = useState(false);
  // Recovery for incomplete specialist reviews: a fresh analysis through the same endpoint (nothing is counted until it finishes).
  const retry = async () => {
    setRetrying(true);
    try {
      await api.startAnalysis(caseId);
      afterStart();
      router.push(caseHref(caseId, "/analysis"));
    } catch (e) {
      afterStart(e);
    } finally {
      setRetrying(false);
    }
  };
  const timeline = useTimeline(caseId);
  const documents = useDocuments(caseId);
  const labs = buildLabSeries(report);
  const charts = labs.filter((s) => s.chartable);
  const review = buildReviewStatus(report);
  const cards = buildEvidenceCards(report);
  const steps = buildNextSteps(report);
  const findings = buildKeyFindings(report);
  const medication = buildMedication(report);
  const timelineModel = timeline.data ? buildTimelineModel(timeline.data) : null;
  const docRows = documents.data ? buildDocumentRows(documents.data) : [];
  const hasFindings = findings.documented.length + findings.attention.length + findings.unclear.length > 0 || !!findings.reviews;
  const hasAny =
    hasFindings || !!medication || charts.length > 0 || labs.length > 0 || review.outcomes || review.stances || cards.length > 0 ||
    steps.questions.length > 0 || steps.warnings.length > 0 || (timelineModel?.points.length ?? 0) > 1 || docRows.length > 0;
  if (!hasAny) return null;
  return (
    <section aria-label="Charts and pictures" className="mb-6 space-y-3" data-testid="visual-summary">
      <h2 className="font-heading text-2xl text-ink">Charts and pictures</h2>
      <p className="text-sm text-muted-foreground">Each part is drawn from your own records and the reviews of them. Where the records do not support a chart, none is drawn.</p>
      {charts.length === 0 && (
        <p className="text-sm text-muted-foreground" data-testid="no-chart-note">
          No test-result chart is drawn: your records have no repeated, dated results that can be compared over time.
        </p>
      )}
      {hasFindings && (
        <Panel title="Where things stand" open>
          <KeyFindingsBoard model={findings} onRetry={() => void retry()} retryBusy={retrying} />
        </Panel>
      )}
      {steps.warnings.length > 0 && (
        <Panel title="What to do next" open>
          {/* The questions themselves are shown once, in their own part of the report and in the question tracker. */}
          <NextStepsPanel steps={{ questions: [], warnings: steps.warnings }} />
        </Panel>
      )}
      {timelineModel && timelineModel.points.length > 1 && (
        <Panel title="Your time line" open>
          <JourneyTimelineStrip model={timelineModel} />
        </Panel>
      )}
      {medication && (
        <Panel title="Your medicines and their review" open>
          <MedicationStatus model={medication} />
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
    </section>
  );
}
