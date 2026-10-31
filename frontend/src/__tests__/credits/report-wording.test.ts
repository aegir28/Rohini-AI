import { describe, expect, it } from "vitest";
import { PUBLIC_PAGES } from "@/content/public-pages";
import { APP } from "@/i18n/app-text";
import { CREDITS_BUY } from "@/i18n/credits-buy-text";
import { CREDITS } from "@/i18n/credits-text";

const BANNED = /credit|क्रेडिट/i;

const allText = (table: Record<string, { en: string; hi: string; hinglish: string }>) =>
  Object.entries(table).flatMap(([key, e]) => [`${key}.en: ${e.en}`, `${key}.hi: ${e.hi}`, `${key}.hinglish: ${e.hinglish}`]);

describe("people see reports, never credits", () => {
  it.each([
    ["the balance and plan words", CREDITS],
    ["the buying words", CREDITS_BUY],
    ["the app's words", APP],
  ])("%s", (_name, table) => {
    const bad = allText(table).filter((line) => BANNED.test(line.slice(line.indexOf(": ") + 2)));
    expect(bad).toEqual([]);
  });

  it("the public terms and FAQ", () => {
    expect(JSON.stringify(PUBLIC_PAGES)).not.toMatch(BANNED);
  });

  it("the balance label is a count of reports, and never negative", async () => {
    const { creditsLabel } = await import("@/i18n/credits-text");
    expect(creditsLabel(3, "en")).toBe("3 reports left");
    expect(creditsLabel(1, "en")).toBe("1 report left");
    expect(creditsLabel(0, "en")).toBe("No reports left");
    expect(creditsLabel(-5, "en")).toBe("No reports left"); // a debt is shown as none left, never as a negative number
    expect(creditsLabel(-5, "hi")).not.toMatch(/-/);
  });
});
