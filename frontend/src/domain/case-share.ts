import { z } from "zod";
import { CaseReportSchema } from "./case-report";

/**
 * Doctor share links: a secure, no-login way to hand a finished review to a doctor. `CreatedShareLink` carries
 * the raw token exactly once (right when it is made); nothing else in this app ever repeats it.
 */
export const ShareStatusSchema = z.enum(["active", "expired", "revoked", "exhausted"]);
export const FeedbackRatingSchema = z.enum(["accurate", "needs_correction", "not_useful"]);

export const CreatedShareLinkSchema = z.object({
  id: z.string().min(1),
  token: z.string().min(1),
  expiresAt: z.string().min(1),
});
export type CreatedShareLink = z.infer<typeof CreatedShareLinkSchema>;

export const ShareLinkSummarySchema = z.object({
  id: z.string().min(1),
  caseId: z.string().min(1),
  runId: z.string().min(1),
  note: z.string().optional(),
  createdAt: z.string().min(1),
  expiresAt: z.string().min(1),
  revokedAt: z.string().optional(),
  maxViews: z.number().int().min(1).optional(),
  viewCount: z.number().int().min(0),
  lastViewedAt: z.string().optional(),
  status: ShareStatusSchema,
});
export type ShareLinkSummary = z.infer<typeof ShareLinkSummarySchema>;

export const ShareLinkFeedbackSchema = z.object({
  linkId: z.string().min(1),
  caseId: z.string().min(1),
  rating: FeedbackRatingSchema,
  note: z.string().optional(),
  createdAt: z.string().min(1),
});
export type ShareLinkFeedback = z.infer<typeof ShareLinkFeedbackSchema>;

/** What a doctor sees when they open a share link: the same case-model report the person sees. */
export const SharedCaseSchema = z.object({
  caseReport: CaseReportSchema,
});
export type SharedCase = z.infer<typeof SharedCaseSchema>;
