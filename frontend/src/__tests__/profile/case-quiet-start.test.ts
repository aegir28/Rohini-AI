import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

describe("the case page has no big 'Review my case' button", () => {
  const page = readFileSync("src/components/chat/case-conversation.tsx", "utf8");
  it("keeps only a quiet 'Start the review' line for a case that has not started", () => {
    expect(page).not.toContain("Review my case");
    expect(page).not.toContain("I’m ready when you are");
    // The words live with the rest of the app's text, in all three languages.
    const words = readFileSync("src/i18n/app-text.ts", "utf8");
    expect(page).toContain("ask.startButton");
    expect(page).toContain("ask.startReview");
    expect(words).toContain("Start the review");
    expect(words).toContain("This case has not been reviewed yet.");
  });
});
