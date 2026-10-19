import type { CSSProperties } from "react";
import type { EvidenceDocument, EvidenceReviewState } from "@/domain/types";
import { te as t, tek as tk } from "@/i18n/evidence-text";
import { ApiError } from "@/lib/api";
import { LineCorrectionSchema, MARK_TYPES } from "@/lib/api/http/evidence";

/** Position of an item over its page picture: percentages of the picture, so it is right at any size and zoom. */
export function boxStyle(box: { x: number; y: number; width: number; height: number }): CSSProperties {
  const pct = (v: number) => `${Math.min(Math.max(v, 0), 1) * 100}%`;
  return { left: pct(box.x), top: pct(box.y), width: pct(Math.min(box.width, 1 - box.x)), height: pct(Math.min(box.height, 1 - box.y)) };
}

export const clarityWords = (c: string) => tk(`evidence.clarity.${c}`);
export const statusWords = (s: string) => tk(`evidence.status.${s}`);
export const markWords = (type: string) => tk(`evidence.mark.type.${MARK_TYPES.includes(type as never) ? type : "unknown"}`);

/** What to tell the person about a document whose evidence is not "ok": plain words, never a code. */
export function documentMessage(doc: EvidenceDocument): string | null {
  if (doc.state === "unreadable") {
    const key = `evidence.fix.${doc.reasonCode ?? "default"}`;
    const text = tk(key);
    return text === key ? t("evidence.fix.default") : text;
  }
  if (doc.state === "detector_unavailable") return t("evidence.state.detectorUnavailable");
  if (doc.state === "low_confidence") return t("evidence.state.lowConfidence");
  return null;
}

export type FailureKind = "conflict" | "other";
/** A failed review as plain words. A stale version is a conflict (refresh); anything else is a calm retry. */
export function reviewFailure(e: unknown): { kind: FailureKind; message: string } {
  if (e instanceof ApiError && e.status === 409) return { kind: "conflict", message: t("evidence.error.conflict") };
  return { kind: "other", message: t("evidence.error.save") };
}

export interface LineForm {
  medicine: string;
  strength: string;
  frequency: string;
  days: string;
}

export type Parsed =
  | { ok: true; value: Record<string, unknown> }
  | { ok: false; errors: Partial<Record<keyof LineForm | "form", string>> };

/** The typed correction of a printed line, validated with the same limits as the server. Empty fields are left out. */
export function parseLineForm(form: LineForm): Parsed {
  const daysText = form.days.trim();
  const days = daysText === "" ? undefined : Number(daysText);
  const raw = {
    medicine_name: form.medicine.trim() || undefined,
    strength: form.strength.trim() || undefined,
    frequency: form.frequency.trim() || undefined,
    duration_days: days,
  };
  if (days !== undefined && !Number.isInteger(days)) return { ok: false, errors: { days: t("evidence.error.invalid") } };
  const r = LineCorrectionSchema.safeParse(raw);
  if (r.success) return { ok: true, value: Object.fromEntries(Object.entries(r.data).filter(([, v]) => v !== undefined)) };
  const errors: Partial<Record<keyof LineForm | "form", string>> = {};
  for (const issue of r.error.issues) {
    const path = issue.path[0];
    const field = path === "medicine_name" ? "medicine" : path === "duration_days" ? "days" : path === "strength" ? "strength" : path === "frequency" ? "frequency" : "form";
    errors[field] = issue.message === "Add at least one value" ? t("evidence.error.invalid") : issue.message;
  }
  return { ok: false, errors };
}

/** The review state a decision will have once the server accepts it (shown at once, rolled back on failure). */
export function optimisticState(current: EvidenceReviewState, action: "confirm" | "correct" | "reject", corrected?: Record<string, unknown>): EvidenceReviewState {
  const status = action === "confirm" ? "confirmed" : action === "correct" ? "corrected" : "rejected";
  return { status, version: current.version + 1, ...(corrected ? { corrected } : {}) };
}

/** Next/previous index for arrow-key movement between overlays (wraps around). */
export function stepIndex(i: number, count: number, key: string): number | null {
  if (count === 0) return null;
  if (key === "ArrowRight" || key === "ArrowDown") return (i + 1) % count;
  if (key === "ArrowLeft" || key === "ArrowUp") return (i - 1 + count) % count;
  if (key === "Home") return 0;
  if (key === "End") return count - 1;
  return null;
}
