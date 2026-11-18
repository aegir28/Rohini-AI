import { z } from "zod";
import { CaseReportSchema } from "@/domain/case-report";
import type { CreatedShareLink, ShareLinkFeedback, ShareLinkSummary, SharedCase } from "@/domain/case-share";

/**
 * Wire <-> domain for doctor share links. The wire is snake_case and strict, like every other resource: a key
 * the backend should not send fails the parse here instead of being dropped. Optional means ABSENT, never null.
 */
export const CreatedShareLinkWireSchema = z.strictObject({
  id: z.string().min(1),
  token: z.string().min(1),
  expires_at: z.string().min(1),
});

export const ShareLinkSummaryWireSchema = z.strictObject({
  id: z.string().min(1),
  case_id: z.string().min(1),
  run_id: z.string().min(1),
  note: z.string().optional(),
  created_at: z.string().min(1),
  expires_at: z.string().min(1),
  revoked_at: z.string().optional(),
  max_views: z.number().int().min(1).optional(),
  view_count: z.number().int().min(0),
  last_viewed_at: z.string().optional(),
  status: z.enum(["active", "expired", "revoked", "exhausted"]),
});

export const ShareLinkFeedbackWireSchema = z.strictObject({
  link_id: z.string().min(1),
  case_id: z.string().min(1),
  rating: z.enum(["accurate", "needs_correction", "not_useful"]),
  note: z.string().optional(),
  created_at: z.string().min(1),
});

export const SharedCaseWireSchema = z.strictObject({
  case_report: CaseReportSchema,
});

export function decodeCreatedShareLink(wire: unknown): CreatedShareLink {
  const w = CreatedShareLinkWireSchema.parse(wire);
  return { id: w.id, token: w.token, expiresAt: w.expires_at };
}

export function decodeShareLinkSummary(wire: unknown): ShareLinkSummary {
  const w = ShareLinkSummaryWireSchema.parse(wire);
  return {
    id: w.id,
    caseId: w.case_id,
    runId: w.run_id,
    note: w.note,
    createdAt: w.created_at,
    expiresAt: w.expires_at,
    revokedAt: w.revoked_at,
    maxViews: w.max_views,
    viewCount: w.view_count,
    lastViewedAt: w.last_viewed_at,
    status: w.status,
  };
}

export function decodeShareLinkFeedback(wire: unknown): ShareLinkFeedback {
  const w = ShareLinkFeedbackWireSchema.parse(wire);
  return { linkId: w.link_id, caseId: w.case_id, rating: w.rating, note: w.note, createdAt: w.created_at };
}

export function decodeSharedCase(wire: unknown): SharedCase {
  const w = SharedCaseWireSchema.parse(wire);
  return { caseReport: w.case_report };
}

export function encodeCreateShareLinkInput(input: {
  runId: string;
  hours?: number;
  maxViews?: number;
  note?: string;
}): Record<string, unknown> {
  const body: Record<string, unknown> = { run_id: input.runId };
  if (input.hours !== undefined) body.hours = input.hours;
  if (input.maxViews !== undefined) body.max_views = input.maxViews;
  if (input.note) body.note = input.note;
  return body;
}

export function encodeSubmitFeedbackInput(input: { rating: string; note?: string }): Record<string, unknown> {
  const body: Record<string, unknown> = { rating: input.rating };
  if (input.note) body.note = input.note;
  return body;
}
