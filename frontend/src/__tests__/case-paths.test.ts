import { describe, expect, it } from "vitest";
import { CASE_PLACEHOLDER, caseHref, caseSection } from "@/lib/case-paths";

describe("case addresses", () => {
  it("keeps the website's addresses exactly as they were", () => {
    expect(caseHref("c1", "", false)).toBe("/cases/c1");
    expect(caseHref("c1", "/report", false)).toBe("/cases/c1/report");
    expect(caseHref("c1", "/print?run=r1", false)).toBe("/cases/c1/print?run=r1");
  });

  it("puts the case id after the question mark in the app, under one placeholder", () => {
    expect(caseHref("c1", "", true)).toBe(`/cases/${CASE_PLACEHOLDER}/?id=c1`);
    expect(caseHref("c1", "/analysis/evidence", true)).toBe(`/cases/${CASE_PLACEHOLDER}/analysis/evidence/?id=c1`);
    expect(caseHref("c1", "/print?run=r1&full=1", true)).toBe(`/cases/${CASE_PLACEHOLDER}/print/?id=c1&run=r1&full=1`);
  });

  it("encodes an id that is not plain text", () => {
    expect(caseHref("a b&c", "/report", true)).toBe(`/cases/${CASE_PLACEHOLDER}/report/?id=a+b%26c`);
  });

  it("finds the part after the id in both builds, with or without a trailing slash", () => {
    expect(caseSection("/cases/c1", "c1", false)).toBe("");
    expect(caseSection("/cases/c1/report", "c1", false)).toBe("/report");
    expect(caseSection(`/cases/${CASE_PLACEHOLDER}/`, "c1", true)).toBe("");
    expect(caseSection(`/cases/${CASE_PLACEHOLDER}/analysis/evidence/`, "c1", true)).toBe("/analysis/evidence");
    expect(caseSection("/profile", "c1", true)).toBe("");
  });
});
