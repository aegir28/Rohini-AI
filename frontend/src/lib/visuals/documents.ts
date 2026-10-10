import type { DocumentItem } from "@/domain/types";

/**
 * What the app can truthfully say about each uploaded file. The API reports four states; finer states
 * (partly read, failed) are not exposed yet, so none is invented here.
 */
export type DocumentOutcome = "read" | "reading" | "needs_attention" | "duplicate";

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
  needs_attention: {
    label: "Could not be read",
    explanation: "We could not read this file well enough to use it. Nothing from it is in the report. A clearer copy or photo may help.",
  },
  duplicate: { label: "Duplicate", explanation: "This looks like a copy of another file, so it was not read twice." },
};

const OUTCOME: Record<DocumentItem["status"], DocumentOutcome> = {
  ready: "read",
  processing: "reading",
  needs_attention: "needs_attention",
  duplicate: "duplicate",
};

export function buildDocumentRows(docs: readonly DocumentItem[]): DocumentRow[] {
  return docs.map((d) => {
    const outcome = OUTCOME[d.status];
    return {
      id: d.id,
      name: d.name,
      outcome,
      label: COPY[outcome].label,
      explanation: d.note ? `${COPY[outcome].explanation} ${d.note}` : COPY[outcome].explanation,
      pages: d.pages,
    };
  });
}

export function documentSummary(rows: readonly DocumentRow[]): Record<DocumentOutcome, number> {
  const out: Record<DocumentOutcome, number> = { read: 0, reading: 0, needs_attention: 0, duplicate: 0 };
  for (const r of rows) out[r.outcome] += 1;
  return out;
}
