import type { PatientReport, ReportItem } from "@/domain/types";

/**
 * "Where things stand": the report's own items sorted into three honest groups. Nothing here is computed from a model:
 * it only regroups what the report already says, so a finding is never shown as more certain than its section made it.
 *   documented  what the records and the person's own words establish (sections 1-2)
 *   attention   what is worth raising with a doctor, with the reason (section 8, high and medium priority)
 *   unclear     what is missing or cannot be judged, and only what changes a decision (sections 5 and 3)
 */
export interface FindingRow {
  id: string;
  text: string;
  evidenceIds: string[];
  why?: string;
  level?: "high" | "medium";
}

export interface ReviewCompletion {
  asked: number;
  completed: number;
  incomplete: string[];
}

export interface KeyFindingsModel {
  documented: FindingRow[];
  attention: FindingRow[];
  unclear: FindingRow[];
  reviews: ReviewCompletion | null;
}

const MAX_DOCUMENTED = 6;
const MAX_ATTENTION = 4;
const MAX_UNCLEAR = 5;
const NOT_A_FINDING_ROLE = new Set(["images", "treatment", "image", "image_observation", "image_limits"]);

const row = (i: ReportItem): FindingRow => ({
  id: i.id as string,
  text: i.text,
  evidenceIds: i.evidenceIds,
  why: i.meta?.why,
});

const real = (i: ReportItem) => i.kind !== "template" && !!i.id;

export function buildKeyFindings(report: PatientReport): KeyFindingsModel {
  const section = (n: number) => report.sections.find((s) => s.number === n)?.items.filter(real) ?? [];
  const documented = [...section(1), ...section(2)]
    .filter((i) => i.kind === "patient_fact" && !NOT_A_FINDING_ROLE.has(i.meta?.role ?? ""))
    .map(row)
    .slice(0, MAX_DOCUMENTED);
  const attention = section(8)
    .filter((i) => i.meta?.priority === "high" || i.meta?.priority === "medium")
    .map((i) => ({ ...row(i), level: i.meta?.priority as "high" | "medium" }))
    .slice(0, MAX_ATTENTION);
  const unclear = [
    ...section(3).filter((i) => i.flag === "uncertain" && !i.meta?.medicine),
    ...section(5).filter((i) => i.flag === "missing" || i.meta?.item),
  ]
    .map(row)
    .slice(0, MAX_UNCLEAR);
  const counts = section(7).find((i) => i.id === "spec_counts");
  const asked = Number(counts?.meta?.asked);
  const completed = Number(counts?.meta?.completed);
  const note = report.sections.find((s) => s.number === 7)?.items.find((i) => i.kind === "template" && /could not be completed/.test(i.text));
  const incomplete = note ? note.text.replace(/^[^:]*:\s*/, "").replace(/\.$/, "").split(/,\s*/).filter(Boolean) : [];
  const reviews = Number.isFinite(asked) && asked > 0 && Number.isFinite(completed) ? { asked, completed, incomplete } : null;
  return { documented, attention, unclear, reviews };
}
