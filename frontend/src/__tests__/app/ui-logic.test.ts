import { describe, expect, it } from "vitest";
import { dayPart, greeting, ta, APP } from "@/i18n/app-text";
import {
  FINDING_LABELS,
  STAR_COUNT,
  findingLabel,
  groupByDay,
  isSlow,
  litStars,
  questionsText,
  tipIndex,
  whatsappHref,
} from "@/lib/app/ui-logic";

describe("finding labels", () => {
  it("lets a flag decide first", () => {
    expect(findingLabel({ kind: "patient_fact", flag: "uncertain" })).toBe("uncertain");
    expect(findingLabel({ kind: "interpretation", flag: "missing" })).toBe("missing");
    expect(findingLabel({ kind: "patient_fact", flag: "disagreement" })).toBe("differ");
  });
  it("calls a reasoned view an interpretation and records or references a fact", () => {
    expect(findingLabel({ kind: "interpretation" })).toBe("interpretation");
    expect(findingLabel({ kind: "patient_fact" })).toBe("fact");
    expect(findingLabel({ kind: "external_evidence" })).toBe("fact");
  });
  it("never guesses urgent from a line", () => {
    for (const kind of ["patient_fact", "interpretation", "external_evidence", "template"] as const) {
      expect(findingLabel({ kind })).not.toBe("urgent");
    }
  });
  it("has a word and a meaning in all three languages for every label", () => {
    for (const label of FINDING_LABELS) {
      for (const lang of ["en", "hi", "hinglish"] as const) {
        expect(APP[`label.${label}`]?.[lang]).toBeTruthy();
        expect(APP[`label.${label}.long`]?.[lang]).toBeTruthy();
      }
    }
  });
});

describe("the constellation", () => {
  it("lights stars only from the backend's progress and keeps the last for the finished report", () => {
    expect(litStars(0, "running")).toBe(0);
    expect(litStars(0.5, "running")).toBe(Math.floor(0.5 * STAR_COUNT));
    expect(litStars(0.999, "running")).toBe(STAR_COUNT - 1);
    expect(litStars(1, "running")).toBe(STAR_COUNT - 1);
    expect(litStars(0.2, "complete")).toBe(STAR_COUNT);
  });
  it("copes with nonsense progress", () => {
    expect(litStars(Number.NaN, "running")).toBe(0);
    expect(litStars(-3, "running")).toBe(0);
    expect(litStars(9, "running")).toBe(STAR_COUNT - 1);
  });
  it("is slow only after four minutes", () => {
    const start = "2026-10-28T10:00:00Z";
    expect(isSlow(start, Date.parse("2026-10-28T10:03:00Z"))).toBe(false);
    expect(isSlow(start, Date.parse("2026-10-28T10:05:00Z"))).toBe(true);
    expect(isSlow(undefined, Date.now())).toBe(false);
  });
  it("changes the tip every 15 seconds and wraps round", () => {
    expect(tipIndex(0, 5)).toBe(0);
    expect(tipIndex(14_999, 5)).toBe(0);
    expect(tipIndex(15_000, 5)).toBe(1);
    expect(tipIndex(75_000, 5)).toBe(0);
    expect(tipIndex(10, 0)).toBe(0);
  });
});

describe("cases by date", () => {
  const now = new Date(2026, 9, 28, 20, 0, 0);
  const at = (d: number, h: number) => new Date(2026, 9, d, h).toISOString();
  it("puts today first and the rest under earlier, newest first", () => {
    const cases = [
      { id: "old", updatedAt: at(20, 9) },
      { id: "t1", updatedAt: at(28, 8) },
      { id: "t2", updatedAt: at(28, 18) },
      { id: "mid", updatedAt: at(27, 23) },
    ];
    const g = groupByDay(cases, now);
    expect(g.today.map((c) => c.id)).toEqual(["t2", "t1"]);
    expect(g.earlier.map((c) => c.id)).toEqual(["mid", "old"]);
  });
});

describe("sharing the questions", () => {
  it("numbers them under a heading", () => {
    expect(questionsText("Questions", ["A?", "B?"])).toBe("Questions\n\n1. A?\n2. B?");
  });
  it("builds a WhatsApp link that carries the text safely", () => {
    expect(whatsappHref("a b&c")).toBe("https://wa.me/?text=a%20b%26c");
  });
});

describe("greeting", () => {
  it("follows the time of day", () => {
    expect(dayPart(6)).toBe("morning");
    expect(dayPart(13)).toBe("afternoon");
    expect(dayPart(19)).toBe("evening");
    expect(dayPart(23)).toBe("night");
    expect(dayPart(3)).toBe("night");
  });
  it("uses the first name only, in the person's language", () => {
    expect(greeting("Akshat Gupta", 19, "en")).toBe("Good evening, Akshat");
    expect(greeting("Akshat", 7, "hi")).toBe("सुप्रभात, Akshat");
    expect(greeting("Akshat", 19, "hinglish")).toBe("Shubh sandhya, Akshat");
  });
  it("still greets when there is no name", () => {
    expect(greeting("", 8, "en")).toBe("Good morning");
    expect(greeting(null, 8, "en")).toBe("Good morning");
  });
});

describe("app text", () => {
  it("has English, Hindi and Hinglish for every entry", () => {
    for (const [key, entry] of Object.entries(APP)) {
      expect(entry.en, key).toBeTruthy();
      expect(entry.hi, key).toBeTruthy();
      expect(entry.hinglish, key).toBeTruthy();
    }
  });
  it("keeps the same {placeholders} in every language", () => {
    const vars = (s: string) => (s.match(/\{\w+\}/g) ?? []).sort().join(",");
    for (const [key, entry] of Object.entries(APP)) {
      expect(vars(entry.hi), key).toBe(vars(entry.en));
      expect(vars(entry.hinglish), key).toBe(vars(entry.en));
    }
  });
  it("never shows an engineer's word to a person", () => {
    const banned = /agent|gemini|openai|gpt|stack trace|exception|error code/i;
    for (const [key, entry] of Object.entries(APP)) {
      expect(entry.en, key).not.toMatch(banned);
    }
  });
  it("fills placeholders and falls back to the key", () => {
    expect(ta("credits.count.many", { n: 12 }, "en")).toBe("12 reports left");
    expect(ta("nope.nothing")).toBe("nope.nothing");
  });
});
