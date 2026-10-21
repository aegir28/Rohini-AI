import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

describe("the case page has no big 'Review my case' button", () => {
  const page = readFileSync("src/components/chat/case-conversation.tsx", "utf8");
  it("keeps only a quiet 'Start the review' line for a case that has not started", () => {
    expect(page).not.toContain("Review my case");
    expect(page).not.toContain("I’m ready when you are");
    expect(page).toContain("Start the review");
    expect(page).toContain("This case has not been reviewed yet.");
  });
});
