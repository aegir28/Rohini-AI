import type { CaseStatus, DocumentItem } from "@/domain/types";

/**
 * Which part of a case conversation is showing. Derived from the case status and the document count only, so the
 * thread always matches what the backend says and never invents progress.
 */
export interface ConversationStage {
  /** No review yet: reports can still be added. */
  canAddReports: boolean;
  /** At least one report is in and the review has not started. */
  canReview: boolean;
  /** The review is running. */
  reviewing: boolean;
  /** The review could not finish. */
  failed: boolean;
  /** Results exist (a finished review, possibly with gaps). */
  hasResults: boolean;
}

export function conversationStage(status: CaseStatus, documentCount: number, analysisAvailable: boolean): ConversationStage {
  const notStarted = status === "draft" || status === "awaiting_upload";
  return {
    canAddReports: notStarted,
    canReview: notStarted && documentCount > 0,
    reviewing: status === "processing",
    failed: status === "failed",
    hasResults: analysisAvailable && (status === "complete" || status === "partial"),
  };
}

export interface DocumentIssues {
  /** Reports that could not be read well enough to use. */
  unreadable: DocumentItem[];
  /** Reports that were already added. */
  duplicates: DocumentItem[];
  /** Reports still being read. */
  processing: DocumentItem[];
}

/** What the conversation should say about the state of the reports, from their status alone. */
export function documentIssues(documents: readonly DocumentItem[]): DocumentIssues {
  return {
    unreadable: documents.filter((d) => d.status === "needs_attention"),
    duplicates: documents.filter((d) => d.status === "duplicate"),
    processing: documents.filter((d) => d.status === "processing"),
  };
}
