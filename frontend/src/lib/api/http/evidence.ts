import { z } from "zod";
import {
  EvidenceReviewDataSchema,
  EvidenceReviewResultSchema,
  EvidenceReviewStatusSchema,
  EvidenceClaritySchema,
  EvidenceStateSchema,
} from "@/domain/schemas";
import type { EvidenceReviewData, EvidenceReviewResult } from "@/domain/types";

/**
 * Wire <-> domain for GET /cases/{id}/evidence and POST .../items/{item}/review (contract prescription-evidence.v1).
 * The wire is snake_case and STRICT, like the backend: an unexpected key fails here instead of being dropped.
 * Optional means ABSENT on the wire, never null.
 */
const Box = z.strictObject({ x: z.number(), y: z.number(), width: z.number(), height: z.number() });
const ReviewState = z.strictObject({
  status: EvidenceReviewStatusSchema,
  version: z.number().int().min(0),
  corrected: z.record(z.string(), z.unknown()).optional(),
});
const Line = z.strictObject({
  id: z.string().min(1),
  text: z.string(),
  box: Box,
  clarity: EvidenceClaritySchema,
  review: ReviewState,
  mark_ids: z.array(z.string()),
});
const Mark = z.strictObject({
  id: z.string().min(1),
  mark_type: z.string(),
  box: Box,
  clarity: EvidenceClaritySchema,
  detector: z.string(),
  detector_version: z.string(),
  line_id: z.string().optional(),
  association: z.enum(["assigned", "ambiguous", "unassigned"]),
  review: ReviewState,
});
const Doc = z.strictObject({
  document_id: z.string().min(1),
  state: EvidenceStateSchema,
  detector_available: z.boolean(),
  reason_code: z.string().optional(),
  pages: z.array(
    z.strictObject({
      page: z.number().int().min(1),
      width: z.number().int().positive(),
      height: z.number().int().positive(),
      lines: z.array(Line),
      marks: z.array(Mark),
    }),
  ),
  notes: z.array(
    z.strictObject({ kind: z.literal("ask_doctor_about_marked_line"), annotation_id: z.string(), page: z.number().int(), text: z.string() }),
  ),
});
export const EvidenceReviewWireSchema = z.strictObject({
  schema_version: z.literal("prescription-evidence.v1"),
  case_id: z.string().min(1),
  run_id: z.string().optional(),
  state: EvidenceStateSchema,
  documents: z.array(Doc),
});
export const EvidenceReviewResultWireSchema = z.strictObject({
  item_id: z.string().min(1),
  item_kind: z.enum(["mark", "line"]),
  review: ReviewState,
});

export function decodeEvidenceReview(wire: unknown): EvidenceReviewData {
  const w = EvidenceReviewWireSchema.parse(wire);
  return EvidenceReviewDataSchema.parse({
    schemaVersion: w.schema_version,
    caseId: w.case_id,
    runId: w.run_id,
    state: w.state,
    documents: w.documents.map((d) => ({
      documentId: d.document_id,
      state: d.state,
      detectorAvailable: d.detector_available,
      reasonCode: d.reason_code,
      pages: d.pages.map((p) => ({
        ...p,
        lines: p.lines.map((l) => ({ id: l.id, text: l.text, box: l.box, clarity: l.clarity, review: l.review, markIds: l.mark_ids })),
        marks: p.marks.map((m) => ({
          id: m.id,
          markType: m.mark_type,
          box: m.box,
          clarity: m.clarity,
          detector: m.detector,
          detectorVersion: m.detector_version,
          lineId: m.line_id,
          association: m.association,
          review: m.review,
        })),
      })),
      notes: d.notes.map((n) => ({ kind: n.kind, annotationId: n.annotation_id, page: n.page, text: n.text })),
    })),
  });
}

export function decodeEvidenceReviewResult(wire: unknown): EvidenceReviewResult {
  const w = EvidenceReviewResultWireSchema.parse(wire);
  return EvidenceReviewResultSchema.parse({ itemId: w.item_id, itemKind: w.item_kind, review: w.review });
}

export interface ReviewInput {
  itemKind: "mark" | "line";
  action: "confirm" | "correct" | "reject";
  /** 0 for an item nobody has reviewed yet, otherwise the version last seen (the server refuses a stale one). */
  expectedVersion: number;
  corrected?: Record<string, unknown>;
  note?: string;
}

export function encodeReview(input: ReviewInput): Record<string, unknown> {
  const body: Record<string, unknown> = {
    contract_version: "prescription-evidence.v1",
    item_kind: input.itemKind,
    action: input.action,
    expected_version: input.expectedVersion,
  };
  if (input.corrected && Object.keys(input.corrected).length) body.corrected = input.corrected;
  if (input.note?.trim()) body.note = input.note.trim();
  return body;
}

/** The typed correction for a printed line. Same limits as the backend; empty fields are left out. */
export const LineCorrectionSchema = z
  .object({
    medicine_name: z.string().trim().min(2).max(80).optional(),
    strength: z.string().trim().min(1).max(30).optional(),
    frequency: z
      .string()
      .trim()
      .max(30)
      .regex(/^[A-Za-z0-9][A-Za-z0-9 /+.-]{0,29}$/, "Use short shorthand such as BD, TDS or 1-0-1")
      .optional(),
    duration_days: z.number().int().min(1).max(365).optional(),
  })
  .refine((v) => Object.values(v).some((x) => x !== undefined), { message: "Add at least one value" });

export const MARK_TYPES = ["tick_check", "cross", "circle", "underline", "strike_through", "arrow", "handwritten_correction", "checkbox", "unknown"] as const;
