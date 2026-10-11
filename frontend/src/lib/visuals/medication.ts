import type { PatientReport } from "@/domain/types";

/**
 * The medicine summary. A row exists only for a medicine the records or the person actually name; when no prescription
 * is available the model is a single plain notice and no table. Nothing is filled in for a missing dose or duration.
 */
export interface MedicineRow {
  id: string;
  name: string;
  dose?: string;
  directions?: string;
  duration?: string;
  purpose?: string;
  purposeDocumented: boolean;
  review: string;
  concern: boolean;
  missing?: string;
  evidenceIds: string[];
}

export interface MedicationModel {
  rows: MedicineRow[];
  notice?: { text: string; evidenceIds: string[]; id: string };
}

export function buildMedication(report: PatientReport): MedicationModel | null {
  const items = report.sections.find((s) => s.number === 3)?.items ?? [];
  const rows: MedicineRow[] = items
    .filter((i) => i.kind !== "template" && !!i.id && !!i.meta?.medicine)
    .map((i) => ({
      id: i.id as string,
      name: i.meta?.medicine as string,
      dose: i.meta?.dose,
      directions: i.meta?.frequency,
      duration: i.meta?.duration,
      purpose: i.meta?.reason,
      purposeDocumented: i.meta?.reason_documented !== "no" && !!i.meta?.reason,
      review: i.meta?.response ?? "Not assessed",
      concern: i.meta?.response_code === "safety_concern",
      missing: i.meta?.missing,
      evidenceIds: i.evidenceIds,
    }));
  const notice = items.find((i) => i.kind !== "template" && !!i.id && !i.meta?.medicine);
  if (!rows.length && !notice) return null;
  return { rows, notice: notice ? { id: notice.id as string, text: notice.text, evidenceIds: notice.evidenceIds } : undefined };
}
