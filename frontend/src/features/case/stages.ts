import type { MessageKey } from "@/i18n";
import { caseHref, caseSection } from "@/lib/case-routes";

export interface CaseTab {
  key: string;
  label: MessageKey;
  /** Path under /cases/[caseId]. Empty string is the overview. */
  path: string;
}

/**
 * The whole case navigation: five places. Timeline, specialist perspectives,
 * evidence and "where information differs" are reached from inside Analysis
 * and the Report, never from here.
 */
export const CASE_TABS: CaseTab[] = [
  { key: "overview", label: "tab.overview", path: "" },
  { key: "analysis", label: "tab.analysis", path: "/analysis" },
  { key: "report", label: "tab.report", path: "/report" },
  { key: "questions", label: "tab.questions", path: "/questions" },
  { key: "second-opinion", label: "tab.secondOpinion", path: "/second-opinion" },
];

export function activeTabKey(pathname: string, caseId: string): string | null {
  const rest = caseSection(pathname, caseId);
  if (rest === "" || rest === "/") return "overview";
  const hit = CASE_TABS.find((t) => t.path && (rest === t.path || rest.startsWith(`${t.path}/`)));
  if (hit) return hit.key;
  if (rest.startsWith("/documents")) return "overview";
  return null;
}

/**
 * Where a tab of the case navigation goes. Questions and Second opinion are pages of their own and open themselves;
 * they used to point at "/report#questions" and "/report#second-opinion", which only scrolled the report and so sent
 * people back to the report section. Analysis and Report still open the report (Analysis scrolls to its part of it).
 */
export function tabHref(caseId: string, tab: CaseTab, started: boolean, app?: boolean): string {
  if (started && (tab.key === "analysis" || tab.key === "report")) {
    const report = caseHref(caseId, "/report", app);
    return tab.key === "analysis" ? `${report}#analysis` : report;
  }
  return caseHref(caseId, tab.path, app);
}
