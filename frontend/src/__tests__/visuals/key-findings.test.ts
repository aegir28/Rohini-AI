import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { KeyFindingsBoard } from "@/components/visuals/key-findings-board";
import { MedicationStatus } from "@/components/visuals/medication-status";
import { buildKeyFindings } from "@/lib/visuals/key-findings";
import { buildMedication } from "@/lib/visuals/medication";
import { item, report } from "./support";

// The chip needs the page-level trace provider; here only that a source is offered matters.
vi.mock("@/components/medical/evidence-chip", () => ({
  EvidenceChip: ({ itemId }: { itemId: string }) => createElement("span", { "data-chip": itemId }),
}));

/** SYNTHETIC test data only. */
const base = () =>
  report({
    1: [item("fact_a", { text: "The X-ray report describes a displaced, angulated fracture of the right index finger.", meta: { role: "key_finding" } })],
    2: [item("img", { text: "IMG-001 is an X-ray image.", kind: "interpretation", meta: { role: "image" } })],
    3: [item("med_unlisted", { text: "You say a doctor prescribed medicines, but no prescription is in your records.", kind: "interpretation", flag: "uncertain" })],
    5: [item("j_gap1", { text: "The original X-ray, for comparison: not found in your records.", kind: "interpretation", flag: "missing", meta: { item: "The original X-ray" } })],
    7: [item("spec_counts", { text: "51 reviews were asked and 50 completed.", kind: "interpretation", meta: { asked: "51", completed: "50" } })],
    8: [
      item("issue_1", { text: "Alignment can affect movement.", kind: "interpretation", meta: { priority: "high", why: "Raised by Orthopedics." } }),
      item("issue_2", { text: "A routine note.", kind: "interpretation", meta: { priority: "low" } }),
    ],
  });

describe("key findings (regrouped from the report, never invented)", () => {
  it("separates documented facts, things needing attention and what is unclear", () => {
    const m = buildKeyFindings(base());
    expect(m.documented.map((r) => r.id)).toEqual(["fact_a"]);
    expect(m.attention.map((r) => r.id)).toEqual(["issue_1"]); // low priority is not promoted
    expect(m.unclear.map((r) => r.id).sort()).toEqual(["j_gap1", "med_unlisted"]);
  });
  it("shows an honest completion count and names the specialists that did not finish", () => {
    const r = base();
    r.sections[6].items.push({ text: "These perspectives could not be completed and are not included: Anesthesiology.", kind: "template", evidenceIds: [] } as never);
    const m = buildKeyFindings(r);
    expect(m.reviews).toEqual({ asked: 51, completed: 50, incomplete: ["Anesthesiology"] });
    const html = renderToStaticMarkup(createElement(KeyFindingsBoard, { model: m }));
    expect(html).toContain("50 of 51 specialist reviews completed");
    expect(html).toContain("Not completed: Anesthesiology");
    expect(html).not.toContain("51 of 51");
  });
  it("names each group in words, not by colour alone", () => {
    const html = renderToStaticMarkup(createElement(KeyFindingsBoard, { model: buildKeyFindings(base()) }));
    for (const label of ["Documented", "Needs attention", "Still unclear"]) expect(html).toContain(label);
  });
  it("draws nothing for an empty report", () => {
    expect(renderToStaticMarkup(createElement(KeyFindingsBoard, { model: buildKeyFindings(report()) }))).toBe("");
  });
});

describe("medication summary", () => {
  it("with no prescription it is a plain statement and never a table or an invented dose", () => {
    const m = buildMedication(base());
    expect(m?.rows).toEqual([]);
    expect(m?.notice?.id).toBe("med_unlisted");
    const html = renderToStaticMarkup(createElement(MedicationStatus, { model: m! }));
    expect(html).toContain("no prescription is in your records");
    expect(html).not.toMatch(/Strength:/);
  });
  it("with a documented medicine it shows only what is written and says what is not", () => {
    const r = report({
      3: [item("med_1", { text: "Ibuprofen 400 mg", meta: { medicine: "Ibuprofen", dose: "400 mg", response: "Cannot assess with available information" } })],
    });
    const m = buildMedication(r)!;
    const html = renderToStaticMarkup(createElement(MedicationStatus, { model: m }));
    expect(html).toContain("400 mg");
    expect(html).toContain("not written");
    expect(html).toContain("Cannot assess with available information");
  });
  it("is null when the section is only a template note", () => {
    expect(buildMedication(report({ 3: [{ text: "None", kind: "template", evidenceIds: [] } as never] }))).toBeNull();
  });
});
