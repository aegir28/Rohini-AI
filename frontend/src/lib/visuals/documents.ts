import type { DocumentItem } from "@/domain/types";
import { tr } from "@/i18n";

/**
 * What the app can truthfully say about each uploaded file. The API reports four states; finer states
 * (partly read, failed) are not exposed yet, so none is invented here.
 */
export type DocumentOutcome = "read" | "reading" | "partially_read" | "needs_attention" | "failed" | "duplicate";

export interface DocumentRow {
  id: string;
  name: string;
  outcome: DocumentOutcome;
  label: string;
  explanation: string;
  pages?: number;
}

const COPY: Record<DocumentOutcome, { label: string; explanation: string }> = {
  read: { label: "Read", explanation: "The text was read. Its details can be used in your report." },
  reading: { label: "Still being read", explanation: "This file is being processed. Details from it are not in the report yet." },
  partially_read: {
    label: "Only partly read",
    explanation: "Some pages were read and are used. What is on the other pages is not in the report. A clearer copy of those pages may help.",
  },
  needs_attention: {
    label: "Could not be read",
    explanation: "We could not read this file well enough to use it. Nothing from it is in the report. A clearer copy or photo may help.",
  },
  failed: {
    label: "Reading failed",
    explanation: "Reading this file broke with an error, so nothing from it is in the report. Please add it again or add a PDF.",
  },
  duplicate: { label: "Duplicate", explanation: "This looks like a copy of another file, so it was not read twice." },
};

const OUTCOME: Record<DocumentItem["status"], DocumentOutcome> = {
  ready: "read",
  processing: "reading",
  partially_read: "partially_read",
  needs_attention: "needs_attention",
  failed: "failed",
  duplicate: "duplicate",
};

export function buildDocumentRows(docs: readonly DocumentItem[]): DocumentRow[] {
  return docs.map((d) => {
    const outcome = OUTCOME[d.status];
    return {
      id: d.id,
      name: d.name,
      outcome,
      label: tr(COPY[outcome].label),
      explanation: d.note ? `${tr(COPY[outcome].explanation)} ${d.note}` : tr(COPY[outcome].explanation),
      pages: d.pages,
    };
  });
}

export function documentSummary(rows: readonly DocumentRow[]): Record<DocumentOutcome, number> {
  const out: Record<DocumentOutcome, number> = { read: 0, reading: 0, partially_read: 0, needs_attention: 0, failed: 0, duplicate: 0 };
  for (const r of rows) out[r.outcome] += 1;
  return out;
}
