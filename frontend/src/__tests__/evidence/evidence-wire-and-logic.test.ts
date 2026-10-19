import { describe, expect, it } from "vitest";
import { en } from "@/i18n/en";
import { ApiError } from "@/lib/api";
import { decodeEvidenceReview, decodeEvidenceReviewResult, encodeReview } from "@/lib/api/http/evidence";
import { boxStyle, documentMessage, optimisticState, parseLineForm, reviewFailure, stepIndex } from "@/features/evidence/logic";
import type { EvidenceDocument } from "@/domain/types";

const review = { status: "unreviewed", version: 0 };
const wire = {
  schema_version: "prescription-evidence.v1",
  case_id: "case-1",
  run_id: "run-1",
  state: "ok",
  documents: [
    {
      document_id: "doc-1",
      state: "ok",
      detector_available: true,
      pages: [
        {
          page: 1,
          width: 1200,
          height: 1600,
          lines: [{ id: "ocr_1_0", text: "Tab Paracetamol 500 mg BD", box: { x: 0.1, y: 0.2, width: 0.5, height: 0.04 }, clarity: "clear", review, mark_ids: ["mark_1"] }],
          marks: [
            {
              id: "mark_1",
              mark_type: "strike_through",
              box: { x: 0.1, y: 0.21, width: 0.5, height: 0.01 },
              clarity: "not_fully_clear",
              detector: "pillow-geometric-mark-detector",
              detector_version: "mark-detector.v1",
              line_id: "ocr_1_0",
              association: "assigned",
              review,
            },
          ],
        },
      ],
      notes: [{ kind: "ask_doctor_about_marked_line", annotation_id: "mark_1", page: 1, text: "A line on your prescription appears marked. Ask your doctor whether it still applies." }],
    },
  ],
};

describe("evidence wire", () => {
  it("decodes the strict snake_case wire into the camelCase domain", () => {
    const d = decodeEvidenceReview(wire);
    expect(d.documents[0].pages[0].lines[0].markIds).toEqual(["mark_1"]);
    expect(d.documents[0].pages[0].marks[0]).toMatchObject({ markType: "strike_through", lineId: "ocr_1_0", detectorVersion: "mark-detector.v1" });
    expect(d.runId).toBe("run-1");
  });

  it("refuses a key the contract does not have, and a null where the key should be absent", () => {
    expect(() => decodeEvidenceReview({ ...wire, surprise: 1 })).toThrow();
    const bad = structuredClone(wire);
    (bad.documents[0] as Record<string, unknown>).reason_code = null;
    expect(() => decodeEvidenceReview(bad)).toThrow();
    expect(() => decodeEvidenceReview({ ...wire, schema_version: "prescription-evidence.v2" })).toThrow();
  });

  it("decodes a review result and encodes a request without empty values", () => {
    expect(decodeEvidenceReviewResult({ item_id: "x", item_kind: "line", review: { status: "corrected", version: 2, corrected: { frequency: "BD" } } }).review.version).toBe(2);
    expect(encodeReview({ itemKind: "line", action: "confirm", expectedVersion: 0, note: "  " })).toEqual({
      contract_version: "prescription-evidence.v1",
      item_kind: "line",
      action: "confirm",
      expected_version: 0,
    });
    expect(encodeReview({ itemKind: "mark", action: "correct", expectedVersion: 1, corrected: { annotation_type: "circle" } }).corrected).toEqual({ annotation_type: "circle" });
  });
});

describe("evidence logic", () => {
  it("places a box as percentages of the picture, so it is right at any container size and zoom", () => {
    const style = boxStyle({ x: 0.1, y: 0.2, width: 0.5, height: 0.04 });
    expect(style).toEqual({ left: "10%", top: "20%", width: "50%", height: "4%" });
    for (const size of [{ w: 390, h: 520 }, { w: 1200, h: 1600 }]) {
      const px = (v: string, whole: number) => (parseFloat(v) / 100) * whole;
      expect(px(style.left as string, size.w) / size.w).toBeCloseTo(0.1, 6);
      expect(px(style.top as string, size.h) / size.h).toBeCloseTo(0.2, 6);
    }
    expect(boxStyle({ x: 0.9, y: 0, width: 0.5, height: 0.1 }).width).toBe("10.000000000000002%".replace("10.000000000000002", String(Math.min(0.5, 1 - 0.9) * 100)));
  });

  it("explains every non-ok state in plain words, never a code", () => {
    const doc = (state: EvidenceDocument["state"], reasonCode?: string): EvidenceDocument => ({ documentId: "d", state, detectorAvailable: false, reasonCode, pages: [], notes: [] });
    expect(documentMessage(doc("ok"))).toBeNull();
    expect(documentMessage(doc("unreadable", "image_quality_poor"))).toMatch(/clearer one.*light.*edges/i);
    expect(documentMessage(doc("unreadable", "something_new"))).toMatch(/clearer photo/i);
    expect(documentMessage(doc("detector_unavailable", "detector_failed"))).not.toMatch(/detector_failed|error|failed/i);
    expect(documentMessage(doc("low_confidence"))).toMatch(/not fully clear/i);
  });

  it("validates a line correction with the server's limits and leaves empty fields out", () => {
    expect(parseLineForm({ medicine: "Amoxicillin", strength: "", frequency: "BD", days: "5" })).toEqual({
      ok: true,
      value: { medicine_name: "Amoxicillin", frequency: "BD", duration_days: 5 },
    });
    expect(parseLineForm({ medicine: "", strength: "", frequency: "", days: "" }).ok).toBe(false);
    expect(parseLineForm({ medicine: "A", strength: "", frequency: "", days: "" }).ok).toBe(false);
    const bad = parseLineForm({ medicine: "Amoxicillin", strength: "", frequency: "take two now, then stop!", days: "0" });
    expect(bad.ok).toBe(false);
    if (!bad.ok) expect(Object.keys(bad.errors).sort()).toEqual(["days", "frequency"]);
    expect(parseLineForm({ medicine: "Amoxicillin", strength: "", frequency: "", days: "2.5" }).ok).toBe(false);
  });

  it("turns a stale-version answer into a conflict and anything else into a calm retry", () => {
    expect(reviewFailure(new ApiError(409, "EVIDENCE_REVIEW_CONFLICT", "x", "r")).kind).toBe("conflict");
    const other = reviewFailure(new ApiError(500, "INTERNAL_ERROR", "boom", "r"));
    expect(other.kind).toBe("other");
    expect(other.message).not.toMatch(/boom|500|INTERNAL/);
    expect(reviewFailure(new Error("network")).kind).toBe("other");
  });

  it("shows a decision at once with the next version, and moves between overlays with the arrow keys", () => {
    expect(optimisticState({ status: "unreviewed", version: 0 }, "reject")).toEqual({ status: "rejected", version: 1 });
    expect(optimisticState({ status: "confirmed", version: 3 }, "correct", { frequency: "BD" })).toEqual({ status: "corrected", version: 4, corrected: { frequency: "BD" } });
    expect(stepIndex(0, 3, "ArrowRight")).toBe(1);
    expect(stepIndex(0, 3, "ArrowLeft")).toBe(2);
    expect(stepIndex(1, 3, "Home")).toBe(0);
    expect(stepIndex(1, 3, "a")).toBeNull();
    expect(stepIndex(0, 0, "ArrowRight")).toBeNull();
  });
});

describe("what the person reads", () => {
  const words = Object.entries(en).filter(([k]) => k.startsWith("evidence."));
  it("never shows a raw score, a code, or technical words", () => {
    for (const [key, text] of words) {
      expect(text, key).not.toMatch(/\b0\.\d+\b|confidence|detector|pillow|geometric|schema|json|stack|traceback|[a-z]+_[a-z]+_[a-z]+/i);
    }
  });
  it("never labels a marking as something the patient did", () => {
    for (const [key, text] of words) {
      if (key.startsWith("evidence.mark.type.") || key === "evidence.kind.mark" || key.startsWith("evidence.status.")) {
        expect(text, key).not.toMatch(/took|taken|taking|stopp|skipp|missed|adher|complian|discontinu/i);
      }
    }
  });
});
