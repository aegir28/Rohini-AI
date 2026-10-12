"use client";

import { createContext, useCallback, useContext, useMemo, useState } from "react";
import type { CaseReport, Lang } from "@/domain/case-report";

/** The cross-filter: click a card, a bullet or a chart element and every other part dims what does not match. */
export interface Selection {
  /** What was clicked, in words, shown in the filter bar. */
  label: string;
  ids: ReadonlySet<string>;
}

interface Ctx {
  report: CaseReport;
  lang: Lang;
  caseId: string;
  selection: Selection | null;
  select: (label: string, ids: readonly string[]) => void;
  clear: () => void;
  /** True when nothing is selected, or when `ids` share an entity with the selection. */
  matches: (ids: readonly string[] | undefined) => boolean;
  imageUrls: Record<string, string>;
}

const C = createContext<Ctx | null>(null);

export function DashboardProvider({
  report,
  caseId,
  imageUrls = {},
  children,
}: {
  report: CaseReport;
  caseId: string;
  imageUrls?: Record<string, string>;
  children: React.ReactNode;
}) {
  const [selection, setSelection] = useState<Selection | null>(null);
  const select = useCallback((label: string, ids: readonly string[]) => {
    setSelection((cur) => (cur && cur.label === label ? null : ids.length ? { label, ids: new Set(ids) } : null));
  }, []);
  const clear = useCallback(() => setSelection(null), []);
  const value = useMemo<Ctx>(
    () => ({
      report,
      lang: report.lang,
      caseId,
      selection,
      select,
      clear,
      imageUrls,
      matches: (ids) => !selection || !!ids?.some((i) => selection.ids.has(i)),
    }),
    [report, caseId, selection, select, clear, imageUrls],
  );
  return <C.Provider value={value}>{children}</C.Provider>;
}

export function useDashboard(): Ctx {
  const v = useContext(C);
  if (!v) throw new Error("useDashboard must be used inside DashboardProvider");
  return v;
}
