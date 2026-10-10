import type { PatientReport } from "@/domain/types";

/** Evidence cards: an important finding beside the passage of the uploaded document it rests on. */
export interface EvidenceCardModel {
  id: string;
  title: string;
  statement: string;
  quote?: string;
  evidenceIds: string[];
  uncertain: boolean;
  /** What the report can truthfully say about checking: items only reach the report after the page check. */
  verification: "checked_against_page" | "uncertain_or_conflicting";
}

const MAX_CARDS = 6;

export function buildEvidenceCards(report: PatientReport): EvidenceCardModel[] {
  const out: EvidenceCardModel[] = [];
  for (const section of report.sections) {
    if (section.number !== 2 && section.number !== 4) continue;
    for (const item of section.items) {
      if (item.kind !== "patient_fact" || !item.id || !item.meta?.quote) continue;
      const uncertain = item.flag === "uncertain" || item.flag === "disagreement";
      out.push({
        id: item.id,
        title: item.meta.test ?? (section.number === 4 ? "Test result" : "From your records"),
        statement: item.text,
        quote: item.meta.quote,
        evidenceIds: item.evidenceIds,
        uncertain,
        verification: uncertain ? "uncertain_or_conflicting" : "checked_against_page",
      });
    }
  }
  return out.slice(0, MAX_CARDS);
}
