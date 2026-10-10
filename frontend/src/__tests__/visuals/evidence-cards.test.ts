import { describe, expect, it } from "vitest";
import { buildEvidenceCards } from "@/lib/visuals/evidence-cards";
import { item, lab, report } from "./support";

describe("evidence cards (synthetic data)", () => {
  it("link a finding to the document passage, and mark uncertain ones", () => {
    const cards = buildEvidenceCards(
      report({
        4: [lab("a", { value: "8.2", unit: "%", date: "2026-03-12" })],
        2: [item("rec1", { text: "Synthetic: pain for three weeks.", meta: { quote: "pain for three weeks" }, flag: "uncertain" })],
      }),
    );
    expect(cards.map((c) => c.id)).toEqual(["rec1", "test_a"]);
    expect(cards[0]).toMatchObject({ quote: "pain for three weeks", uncertain: true, verification: "uncertain_or_conflicting", evidenceIds: ["f_rec1"] });
    expect(cards[1]).toMatchObject({ title: "Synthetic HbA1c", verification: "checked_against_page" });
  });
  it("never makes a card from a statement that has no source passage", () => {
    expect(buildEvidenceCards(report({ 2: [item("x", { text: "No quote here" })] }))).toEqual([]);
    expect(buildEvidenceCards(report({ 2: [item("t", { kind: "template", evidenceIds: [], id: undefined })] }))).toEqual([]);
  });
});
