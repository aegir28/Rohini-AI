import { describe, expect, it } from "vitest";
import { CHAT, questionsLeft, tc } from "@/i18n/chat-text";

describe("the chat words", () => {
  it("every string has Hindi and Hinglish text with the same placeholders, and the counter reads right", () => {
    for (const [key, entry] of Object.entries(CHAT)) {
      const names = entry.en.match(/\{\w+\}/g) ?? [];
      for (const lang of ["hi", "hinglish"] as const) {
        expect(entry[lang].length, `${key} ${lang}`).toBeGreaterThan(0);
        for (const n of names) expect(entry[lang], `${key} ${lang}`).toContain(n);
      }
    }
    expect(questionsLeft(0, "en")).toBe("No questions left for this case");
    expect(questionsLeft(1, "hinglish")).toBe("1 sawaal baaki");
    expect(questionsLeft(7, "hi")).toBe("7 सवाल बाकी");
    expect(tc("chat.nope", {}, "hi")).toBe("chat.nope");
  });

  it("no string uses a technical word", () => {
    for (const entry of Object.values(CHAT)) for (const text of Object.values(entry)) expect(text).not.toMatch(/\b(error|exception|timeout|server|json|api|token)\b/i);
  });
});
