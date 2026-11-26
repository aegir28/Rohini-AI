// SPIKE: scores `redact` against the fictional set in eval-set.ts. Counts only; no claim beyond this set.
import { EVAL_DOCS, parseDoc, type GoldKind } from "./eval-set";
import { redact } from "./redact";

export interface EvalReport {
  documents: number;
  goldIdentifiers: number; // n for recall
  found: number; // gold identifiers fully covered by a redaction
  leaked: { doc: number; kind: GoldKind; text: string }[];
  redactions: number; // n for precision
  truePositives: number; // redactions overlapping a gold identifier
  falsePositives: { doc: number; text: string }[];
  keepStrings: number;
  keepSurvived: number;
  keepDamaged: { doc: number; text: string }[];
  recall: number;
  precision: number;
}

export function evaluate(): EvalReport {
  const rep: EvalReport = {
    documents: EVAL_DOCS.length, goldIdentifiers: 0, found: 0, leaked: [], redactions: 0, truePositives: 0,
    falsePositives: [], keepStrings: 0, keepSurvived: 0, keepDamaged: [], recall: 0, precision: 0,
  };
  EVAL_DOCS.forEach((annotated, i) => {
    const doc = parseDoc(annotated);
    const res = redact(doc.text);
    for (const g of doc.gold) {
      rep.goldIdentifiers += 1;
      const covered = res.entities.some((e) => e.start <= g.start && e.end >= g.end);
      if (covered) rep.found += 1;
      else rep.leaked.push({ doc: i + 1, kind: g.kind, text: g.text });
    }
    for (const e of res.entities) {
      rep.redactions += 1;
      if (doc.gold.some((g) => e.start < g.end && g.start < e.end)) rep.truePositives += 1;
      else rep.falsePositives.push({ doc: i + 1, text: e.original });
    }
    for (const k of doc.keep) {
      rep.keepStrings += 1;
      const damaged = res.entities.some((e) => e.start < k.start + k.text.length && k.start < e.end);
      if (damaged) rep.keepDamaged.push({ doc: i + 1, text: k.text });
      else rep.keepSurvived += 1;
    }
  });
  rep.recall = rep.goldIdentifiers ? rep.found / rep.goldIdentifiers : 0;
  rep.precision = rep.redactions ? rep.truePositives / rep.redactions : 0;
  return rep;
}
