import type { ReportStatus } from "./schemas";

/**
 * Case pages carry the case id in the query string (`/report?id=…`) rather than the path. That works unchanged in the
 * website and in the phone app's static export (which cannot know case ids at build time).
 */
export const caseHref = (page: "analysis" | "report" | "ask", caseId: string): string => `/${page}?id=${encodeURIComponent(caseId)}`;

/** A report that is still being prepared (or failed) opens the live analysis screen; a finished one opens the report. */
export const reportHref = (caseId: string, status: ReportStatus): string => (status === "ready" || status === "partial" ? caseHref("report", caseId) : caseHref("analysis", caseId));
