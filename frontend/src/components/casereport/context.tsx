"use client";

import { createContext, useContext } from "react";
import type { CaseReport, Lang, ReadingLevel } from "@/domain/case-report";

export interface CaseReportCtx {
  report: CaseReport;
  caseId: string;
  lang: Lang;
  level: ReadingLevel;
  /** Open the source of one entity (its document, page and the exact words). */
  openEvidence: (entityId: string) => void;
  /** Image URLs by document id, when the page can show them (short-lived signed URLs; none in the demo). */
  imageUrls: Record<string, string>;
}

const Ctx = createContext<CaseReportCtx | null>(null);
export const CaseReportProvider = Ctx.Provider;

export function useCaseReportCtx(): CaseReportCtx {
  const v = useContext(Ctx);
  if (!v) throw new Error("useCaseReportCtx must be used inside CaseReportProvider");
  return v;
}

export function label(report: CaseReport, key: string, lang: Lang): string {
  const l = report.labels[key] ?? {};
  return l[lang] ?? l.en ?? key;
}
