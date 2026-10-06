import type { CaseStatus } from "@/domain/types";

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
