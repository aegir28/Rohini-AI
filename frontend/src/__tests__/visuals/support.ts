import type { PatientReport, ReportItem } from "@/domain/types";

/** SYNTHETIC test data only. Every name and value below is made up for regression tests. */
export function item(id: string, over: Partial<ReportItem> = {}): ReportItem {
  return { id, text: `Synthetic item ${id}`, kind: "patient_fact", evidenceIds: [`f_${id}`], ...over } as ReportItem;
}

export function lab(id: string, o: { test?: string; value?: string; unit?: string; date?: string; range?: string; result?: string; marked?: string }): ReportItem {
  const meta: Record<string, string> = { kind: "lab", test: o.test ?? "Synthetic HbA1c", date: o.date ?? "No date in the records", quote: `quote ${id}` };
  if (o.value !== undefined) meta.value = o.value;
  if (o.unit) meta.unit = o.unit;
  if (o.range) meta.reference_range = o.range;
  if (o.marked) meta.marked = o.marked;
  meta.result = o.result ?? o.value ?? "No result is written in the record";
  return item(`test_${id}`, { meta });
}

export function report(sections: Record<number, ReportItem[]> = {}): PatientReport {
  return {
    schema_version: "report.v2",
    id: "r1",
    caseId: "c1",
    runId: "run1",
    generatedAt: "2026-01-01",
    sections: Array.from({ length: 12 }, (_, i) => ({
      number: i + 1,
      type: "list",
      items: sections[i + 1] ?? [],
    })),
  } as unknown as PatientReport;
}
