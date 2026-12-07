import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { broadScreen, isUrgent, screenUrgent, serverScreen, urgentReply, URGENT_TEXT } from "@/v2/lib/urgent";

const load = (name: string) =>
  JSON.parse(readFileSync(fileURLToPath(new URL(`../../../../backend/tests/fixtures/${name}`, import.meta.url)), "utf8")) as {
    cases: { name: string; text: string; currentSymptoms?: string[]; redFlag: boolean; category: string | null }[];
  };

describe("the patient app's red-flag table matches the backend's own fixtures", () => {
  for (const f of ["safety_cases.json", "safety_cases_indic.json"]) {
    for (const c of load(f).cases) {
      // ticked-symptom cases have no text to screen
      if (c.currentSymptoms?.length) continue;
      it(`${f}: ${c.name}`, () => {
        const got = serverScreen(c.text);
        expect(got !== null).toBe(c.redFlag);
        if (c.redFlag && c.category) expect(got).toBe(c.category);
      });
    }
  }
});

describe("the wider chat table (English, Hindi, Hinglish)", () => {
  it.each([
    ["I have chest tightness", "cardiac"],
    ["chest pain since morning", "cardiac"],
    ["I am breathless", "breathing"],
    ["there is bleeding that is heavy", "bleeding"],
    ["my face is drooping and speech is slurred speech", "stroke"],
    ["he had a seizure", "seizure"],
    ["I fainted", "fainting"],
    ["I want to kill myself", "self_harm"],
    ["I want to end my life", "self_harm"],
    ["seene mein dard hai", "cardiac"],
    ["सीने में दर्द है", "cardiac"],
    ["saans phool rahi hai", "breathing"],
    ["मैं मरना चाहता हूँ", "self_harm"],
    ["aatmahatya ke vichar", "self_harm"],
  ])("%s -> %s", (text, cat) => {
    expect(broadScreen(text)).toBe(cat);
    expect(isUrgent(text)).toBe(true);
  });
  it("self-harm outranks everything else in the same message", () => {
    expect(broadScreen("chest pain and I want to die")).toBe("self_harm");
  });
  it("ordinary questions are not urgent", () => {
    for (const t of ["What does my LDL value mean?", "Explain that in simpler language.", "Help me understand my blood test report", "Prepare me for a second opinion"]) expect(isUrgent(t)).toBe(false);
  });
});

describe("findings", () => {
  it("words the server would also stop are firm; loose words can be acknowledged except self-harm", () => {
    expect(screenUrgent("chest pain right now")).toEqual({ category: "cardiac", firm: true });
    expect(screenUrgent("I get chest tightness when I climb stairs")).toEqual({ category: "cardiac", firm: false });
    expect(screenUrgent("I feel like I want to die")?.firm).toBe(true);
  });
  it("the reply carries 112 and 108, and Tele-MANAS 14416 for self-harm", () => {
    expect(urgentReply("cardiac")).toBe(URGENT_TEXT);
    expect(URGENT_TEXT).toMatch(/112 or 108/);
    expect(urgentReply("self_harm")).toMatch(/14416/);
    expect(URGENT_TEXT).toMatch(/Tele-MANAS 14416/);
  });
});
