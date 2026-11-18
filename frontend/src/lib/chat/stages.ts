import type { CaseStatus, DocumentItem } from "@/domain/types";

/**
 * Which part of a case conversation is showing. Derived from the case status and the document count only, so the
 * thread always matches what the backend says and never invents progress.
 */
export interface ConversationStage {
  /** No review yet: reports can still be added. */
  canAddReports: boolean;
  /** The review has not started. Reports are optional: the person's own written description is enough. */
  canReview: boolean;
  /** The review is running. */
  reviewing: boolean;
  /** The review could not finish. */
  failed: boolean;
  /** Results exist (a finished review, possibly with gaps). */
  hasResults: boolean;
}

export function conversationStage(status: CaseStatus, _documentCount: number, analysisAvailable: boolean): ConversationStage {
  const notStarted = status === "draft" || status === "awaiting_upload";
  return {
    canAddReports: notStarted,
    canReview: notStarted,
    reviewing: status === "processing",
    failed: status === "failed",
    hasResults: analysisAvailable && (status === "complete" || status === "partial"),
  };
}

/**
 * A finished review whose result has not arrived yet. The screen shows a calm wait for it, never the intake notes (which
 * used to flash up and then jump away). After `gaveUp` (the result never came) it shows what it has instead.
 */
export function resultIsArriving(status: CaseStatus, analysisAvailable: boolean, gaveUp: boolean): boolean {
  return (status === "complete" || status === "partial") && !analysisAvailable && !gaveUp;
}

export interface DocumentIssues {
  /** Reports that could not be read well enough to use, or whose reading failed. */
  unreadable: DocumentItem[];
  /** Reports of which only some pages could be read. */
  partial: DocumentItem[];
  /** Reports that were already added. */
  duplicates: DocumentItem[];
  /** Reports still being read. */
  processing: DocumentItem[];
}

/** What the conversation should say about the state of the reports, from their status alone. */
export function documentIssues(documents: readonly DocumentItem[]): DocumentIssues {
  return {
    unreadable: documents.filter((d) => d.status === "needs_attention" || d.status === "failed"),
    partial: documents.filter((d) => d.status === "partially_read"),
    duplicates: documents.filter((d) => d.status === "duplicate"),
    processing: documents.filter((d) => d.status === "processing"),
  };
}
