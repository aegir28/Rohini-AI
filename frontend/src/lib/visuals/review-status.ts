import type { PatientReport, ReportItem } from "@/domain/types";

/**
 * Review status and agreement, taken from counts the backend defines from real results (the specialist outcome
 * classification and the Interim Doctor's per-item stances). A total that is not in the report is not shown.
 */
export interface OutcomeCounts {
  asked: number;
  completed: number;
  notCompleted: number;
  materialConcern: number;
  discussionPoint: number;
  needsInformation: number;
  noMaterialConcern: number;
}

export interface StanceCounts {
  total: number;
  agrees: number;
  partiallyAgrees: number;
  disagrees: number;
  unsupported: number;
  insufficient: number;
}

export interface ReviewStatus {
  outcomes?: OutcomeCounts;
  stances?: StanceCounts;
  /** Names of specialist reviews that did not complete, when the report names them. */
  notCompletedText?: string;
  notCompletedNames?: string[];
}

const int = (v: string | undefined): number | undefined => {
  if (v === undefined || !/^\d+$/.test(v)) return undefined;
  return Number(v);
};

/** The backend names the item exactly `id`; the demo data suffixes it with the scenario, so both are accepted. */
const find = (report: PatientReport, id: string): ReportItem | undefined =>
  report.sections.flatMap((s) => s.items).find((i) => i.id === id || (i.id?.startsWith(`${id}_`) ?? false));

export function buildReviewStatus(report: PatientReport): ReviewStatus {
  const out: ReviewStatus = {};
  const sc = find(report, "spec_counts")?.meta;
  const asked = int(sc?.asked);
  const completed = int(sc?.completed);
  const parts = ["material_concern", "discussion_point", "needs_information", "no_material_concern"].map((k) => int(sc?.[k]) ?? 0);
  const outcomesSum = parts.reduce((a, b) => a + b, 0);
  // Shown only when the categories add up to the completed reviews: a bar whose parts do not match its total would
  // be a made-up picture.
  if (sc && asked !== undefined && completed !== undefined && completed <= asked && outcomesSum === completed) {
    out.outcomes = {
      asked,
      completed,
      notCompleted: asked - completed,
      materialConcern: int(sc.material_concern) ?? 0,
      discussionPoint: int(sc.discussion_point) ?? 0,
      needsInformation: int(sc.needs_information) ?? 0,
      noMaterialConcern: int(sc.no_material_concern) ?? 0,
    };
  }
  const ss = find(report, "idoc_stance_summary")?.meta;
  const total = int(ss?.total);
  if (ss && total !== undefined) {
    out.stances = {
      total,
      agrees: int(ss.agrees) ?? 0,
      partiallyAgrees: int(ss.partially_agrees) ?? 0,
      disagrees: int(ss.disagrees) ?? 0,
      unsupported: int(ss.unsupported_by_evidence) ?? 0,
      insufficient: int(ss.insufficient_information) ?? 0,
    };
  }
  const exec = find(report, "idoc_exec_status");
  if (exec) {
    out.notCompletedText = exec.text;
    out.notCompletedNames = exec.meta?.names ? exec.meta.names.split("; ") : undefined;
  }
  return out;
}
