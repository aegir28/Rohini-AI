import { describe, expect, it } from "vitest";
import { ageDiffers, statedAge } from "@/lib/chat/intake";

describe("the age written in a story", () => {
  it.each([
    ["52-year-old man. For 3 weeks he has had chest heaviness.", 52],
    ["My mother is 67 years old and has diabetes", 67],
    ["Male, aged 41, knee pain", 41],
    ["She is a 8 yo girl with fever", 8],
    ["मेरे पिता 70 साल के हैं", 70],
  ])("reads %j as %i", (text, age) => expect(statedAge(text)).toBe(age));

  it("never mistakes a duration for an age", () => {
    expect(statedAge("Known diabetes for 8 years and high blood pressure for 5 years. Pain for 3 weeks.")).toBeNull();
    expect(statedAge("He has been on metformin for 12 years")).toBeNull();
  });

  it("ignores impossible ages", () => {
    expect(statedAge("a 250-year-old tree")).toBeNull();
  });

  it("calls two or more years apart a mismatch, but not a birthday", () => {
    expect(ageDiffers(52, 25)).toBe(true);
    expect(ageDiffers(26, 25)).toBe(false);
    expect(ageDiffers(null, 25)).toBe(false);
  });
});
