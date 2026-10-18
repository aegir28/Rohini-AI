import { describe, expect, it } from "vitest";
import { PrescriptionEvidenceSchema } from "@/domain/schemas";

const base = {
  schemaVersion: "prescription-evidence.v1",
  documentId: "doc-1",
  sourceDocumentRef: "private://documents/doc-1",
  coordinateSystem: "normalized_0_1",
  generatedBy: "ocr-only.v1",
  detectorAvailable: false,
  pages: [{
    page: 1, width: 1200, height: 1600, coordinateSystem: "normalized_0_1", sourceImageRef: "private://documents/doc-1/page-1",
    printedOcr: [{ id: "ocr-1", text: "Amoxicillin 500 mg", geometry: { x: 0.1, y: 0.2, width: 0.4, height: 0.03 }, confidence: undefined, sourceRef: "doc-1/page-1/ocr-1" }],
    annotations: [{ id: "mark-1", type: "unknown", geometry: { x: 0.5, y: 0.2, width: 0.03, height: 0.02 }, detector: "none", detectorVersion: "none", confidence: undefined, uncertain: true, associationState: "unassigned", evidenceRefs: [] }],
  }],
};

describe("PrescriptionEvidenceSchema", () => {
  it("keeps printed OCR separate from uncertain annotations", () => {
    const parsed = PrescriptionEvidenceSchema.parse(base);
    expect(parsed.pages[0].printedOcr[0].text).toContain("Amoxicillin");
    expect(parsed.pages[0].annotations[0].uncertain).toBe(true);
  });

  it("rejects unsupported versions and out-of-range geometry", () => {
    expect(() => PrescriptionEvidenceSchema.parse({ ...base, schemaVersion: "prescription-evidence.v2" })).toThrow();
    expect(() => PrescriptionEvidenceSchema.parse({ ...base, pages: [{ ...base.pages[0], printedOcr: [{ ...base.pages[0].printedOcr[0], geometry: { x: -1, y: 0, width: 0.2, height: 0.1 } }] }]})).toThrow();
  });
});
