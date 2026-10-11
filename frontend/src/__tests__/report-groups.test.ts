import { describe, expect, it } from "vitest";
import { REPORT_GROUPS } from "@/components/report/report-view";

describe("report groups", () => {
  it("cover sections 1-12 exactly once", () => {
    const all = REPORT_GROUPS.flatMap((g) => g.sections).sort((a, b) => a - b);
    expect(all).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]);
  });
  it("lead with the five patient-facing parts in order", () => {
    expect(REPORT_GROUPS.slice(0, 5).map((g) => g.key)).toEqual([1, 2, 3, 4, 5].map((n) => `reportGroup.${n}`));
    expect(REPORT_GROUPS.slice(0, 5).every((g) => g.open)).toBe(true);
  });
});
