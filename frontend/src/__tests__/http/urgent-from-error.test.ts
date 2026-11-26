import { describe, expect, it } from "vitest";
import { ApiError } from "@/lib/api/http/client";
import { urgentFromError } from "@/lib/api/error-text";

describe("urgentFromError (the server's own red-flag screen at case creation)", () => {
  it("turns URGENT_HELP_NEEDED into the urgent-care result, keeping only the category", () => {
    const e = new ApiError(422, "URGENT_HELP_NEEDED", "x", "req_test", { red_flag: true, category: "self_harm" });
    expect(urgentFromError(e)).toEqual({ redFlag: true, matched: [], category: "self_harm" });
  });

  it("still stops when the category is missing or unknown", () => {
    const e = new ApiError(422, "URGENT_HELP_NEEDED", "x", "req_test", { category: "made_up" });
    expect(urgentFromError(e)).toEqual({ redFlag: true, matched: [] });
  });

  it("ignores every other error", () => {
    expect(urgentFromError(new ApiError(423, "NEW_CASES_PAUSED", "x", "req_test"))).toBeNull();
    expect(urgentFromError(new Error("boom"))).toBeNull();
  });
});
