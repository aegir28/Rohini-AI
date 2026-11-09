import { describe, expect, it } from "vitest";
import { REPORT_GROUPS } from "@/components/report/report-view";
import { tk } from "@/i18n";

describe("report groups", () => {
  it("cover sections 1-12 exactly once", () => {
    const all = REPORT_GROUPS.flatMap((g) => g.sections).sort((a, b) => a - b);
    expect(all).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]);
  });
  it("lead with the five patient-facing parts in order", () => {
    expect(REPORT_GROUPS.slice(0, 5).map((g) => g.key)).toEqual([1, 2, 3, 4, 5].map((n) => `reportGroup.${n}`));
  });
  it("open only what was found and what to discuss; the rest start collapsed", () => {
    expect(REPORT_GROUPS.filter((g) => g.open).map((g) => g.key)).toEqual(["reportGroup.1", "reportGroup.5"]);
  });
  it("are named for what the person needs: found, attention, medicines, unclear, discuss next", () => {
    expect(REPORT_GROUPS.slice(0, 5).map((g) => tk(g.key))).toEqual([
      "What Rohini AI found",
      "What needs attention, and why",
      "Medication review",
      "What remains unclear",
      "What to discuss next",
    ]);
  });
  it("keep the questions together and the processing detail in the closed group", () => {
    expect(REPORT_GROUPS[4].sections).toEqual([9, 10]);
    expect(REPORT_GROUPS[5].open).toBeUndefined();
    expect(REPORT_GROUPS[5].sections).toContain(7);
  });
});
