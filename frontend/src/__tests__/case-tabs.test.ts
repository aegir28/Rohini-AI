import { describe, expect, it } from "vitest";
import { CASE_TABS, tabHref } from "@/features/case/stages";

const tab = (key: string) => CASE_TABS.find((t) => t.key === key)!;

describe("case navigation tabs", () => {
  it.each([true, false])("Questions opens its own page, not the report (app=%s)", (app) => {
    const href = tabHref("c1", tab("questions"), true, app);
    expect(href).toContain("/questions");
    expect(href).not.toContain("/report");
    expect(href).not.toContain("#");
  });

  it.each([true, false])("Second opinion opens its own page, not the report (app=%s)", (app) => {
    const href = tabHref("c1", tab("second-opinion"), true, app);
    expect(href).toContain("/second-opinion");
    expect(href).not.toContain("/report");
    expect(href).not.toContain("#");
  });

  it("keeps the phone app's address shape (id after the question mark)", () => {
    expect(tabHref("c1", tab("questions"), true, true)).toBe("/cases/_/questions/?id=c1");
    expect(tabHref("c1", tab("second-opinion"), true, true)).toBe("/cases/_/second-opinion/?id=c1");
  });

  it("Analysis and Report still open the report, Chat the conversation", () => {
    expect(tabHref("c1", tab("analysis"), true, false)).toBe("/cases/c1/report#analysis");
    expect(tabHref("c1", tab("report"), true, false)).toBe("/cases/c1/report");
    expect(tabHref("c1", tab("analysis"), true, true)).toBe("/cases/_/report/?id=c1#analysis");
    expect(tabHref("c1", tab("overview"), true, false)).toBe("/cases/c1");
  });
});
