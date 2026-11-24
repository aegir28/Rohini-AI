import { z } from "zod";

/**
 * Confirmed Case File v0 (behind the backend flag ADVISORAI_CONFIRMED_CASE_FILE_ENABLED, off by default): the short list
 * of key facts a doctor is asked to check on a shared case, and what the patient then sees on their own case. A fact is
 * a line the report already shows, in the report's own words. The AI text is never rewritten: a correction sits beside it.
 */
export const FactKindSchema = z.enum(["medicine", "condition", "allergy", "result", "date"]);
export type FactKind = z.infer<typeof FactKindSchema>;
export const FactStateSchema = z.enum(["confirmed", "corrected", "not_sure"]);
export type FactState = z.infer<typeof FactStateSchema>;

export const CaseFactSchema = z.object({
  key: z.string().min(1),
  kind: FactKindSchema,
  label: z.string().min(1),
  state: FactStateSchema.optional(),
  correction: z.string().optional(),
});
export type CaseFact = z.infer<typeof CaseFactSchema>;

export const CaseFactsSchema = z.object({
  facts: z.array(CaseFactSchema),
  overall: z.boolean(),
});
export type CaseFacts = z.infer<typeof CaseFactsSchema>;

export const FactReviewSchema = z.object({
  reviewedAt: z.string().min(1),
  confirmed: z.number().int().min(0),
  corrected: z.number().int().min(0),
  notSure: z.number().int().min(0),
  correctedFacts: z.array(z.object({ key: z.string().min(1), kind: FactKindSchema, label: z.string().min(1), correction: z.string().min(1) })),
});
export type FactReview = z.infer<typeof FactReviewSchema>;
