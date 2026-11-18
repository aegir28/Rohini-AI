import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { concernError, parseAge, RED_FLAGS } from "@/lib/chat/intake";
import { routeIntent, SECTION_CHIPS } from "@/lib/chat/intent";
import { conversationStage } from "@/lib/chat/stages";

describe("starting a conversation", () => {
  const chatHome = readFileSync(join("src", "components", "chat", "chat-home.tsx"), "utf8");

  it("takes age and sex from the chosen person, keeps safety inline, and guards duplicate submits", () => {
    expect(chatHome).toContain("if (!known)");
    // Send checks the words for danger signs first; only then does a case exist.
    expect(chatHome).toContain("if (result.redFlag)");
    expect(chatHome).toContain('setPhase("safety")');
    expect(chatHome.indexOf("api.safetyCheck")).toBeLessThan(chatHome.indexOf("api.createCase"));
    // Nothing is sent until the person chooses "Continue anyway"; a second tap on Send while working does nothing.
    expect(chatHome).toContain("void run(story, true)");
    expect(chatHome).toContain('if (phase !== "compose") return;');
  });

  it("does not ask for age, sex or language on the start screen", () => {
    expect(chatHome).not.toContain("LanguagePicker");
    expect(chatHome).not.toContain("SexPicker");
    expect(chatHome).not.toContain("Unknown / approximate");
    expect(chatHome).not.toContain('type="number"');
  });

  it("needs a little substance before a case is started", () => {
    expect(concernError("")).not.toBeNull();
    expect(concernError("   short ")).not.toBeNull();
    expect(concernError("My doctor suggested surgery.")).toBeNull();
  });

  it("accepts a whole-number age from 1 to 120 and nothing else", () => {
    expect(parseAge(" 52 ")).toBe(52);
    expect(parseAge("1")).toBe(1);
    expect(parseAge("120")).toBe(120);
    for (const bad of ["", "0", "121", "-3", "4.5", "forty", "5e1", "1234"]) expect(parseAge(bad)).toBeNull();
  });

  it("keeps every red-flag symptom the safety check relies on", () => {
    expect(RED_FLAGS.map((f) => f.id)).toEqual(["chest_pain_now", "stroke_signs", "breathless_rest", "heavy_bleeding", "self_harm"]);
  });
});

describe("matching a typed message to a part of the case", () => {
  it.each([
    ["Can I see my report?", "report"],
    ["download the pdf", "report"],
    ["what questions should I ask my doctor", "questions"],
    ["where did this come from? show the sources", "evidence"],
    ["compare with the second opinion", "secondOpinion"],
    ["I saw another doctor", "secondOpinion"],
    ["which documents did you read", "documents"],
    ["what did you find in the analysis", "summary"],
  ])("%s -> %s", (text, section) => {
    expect(routeIntent(text)).toBe(section);
  });

  it("answers honestly (null) when nothing matches or the message is empty", () => {
    expect(routeIntent("hello there")).toBeNull();
    expect(routeIntent("   ")).toBeNull();
  });

  it("every suggestion chip leads somewhere", () => {
    for (const chip of SECTION_CHIPS) expect(routeIntent(chip.label)).toBe(chip.section);
  });
});

describe("what the conversation shows", () => {
  it("follows the case status", () => {
    const stage = (s: Parameters<typeof conversationStage>[0], docs: number, done = false) => conversationStage(s, docs, done);
    expect(stage("draft", 0)).toMatchObject({ canAddReports: true, canReview: true }); // reports are optional
    expect(stage("awaiting_upload", 2)).toMatchObject({ canAddReports: true, canReview: true });
    expect(stage("processing", 2)).toMatchObject({ canAddReports: false, reviewing: true, hasResults: false });
    expect(stage("failed", 2)).toMatchObject({ failed: true, hasResults: false });
    expect(stage("complete", 2, true)).toMatchObject({ hasResults: true, canAddReports: false, canReview: false });
    expect(stage("partial", 2, true).hasResults).toBe(true);
    // Results never show for a finished case that has no analysis behind it.
    expect(stage("complete", 2, false).hasResults).toBe(false);
  });
});

describe("the chat screens speak plainly", () => {
  const FORBIDDEN = /\b(agents?|workflows?|n8n|orchestrat\w*|providers?|gateway|llm|gpt|openai|pipeline|models?)\b/i;
  const dirs = ["src/components/chat", "src/lib/chat"];
  const files = dirs.flatMap((d) => readdirSync(d).map((f) => join(d, f)));

  it("finds the chat sources", () => {
    expect(files.length).toBeGreaterThanOrEqual(8);
  });

  it.each(files)("%s names no technical concept to the person", (file) => {
    const text = readFileSync(file, "utf8");
    // Comments may explain the design; only strings and JSX text reach a person.
    const visible = text
      .split("\n")
      .filter((line) => !/^\s*(\/\/|\/\*|\*)/.test(line))
      .join("\n")
      .replaceAll("Rohini AI", "the app"); // the product name is not a technical concept
    expect(visible.match(FORBIDDEN)?.[0] ?? null).toBeNull();
  });
});

describe("the specialist viewpoints and the report of unreadable documents", () => {
  it("routes a question about the specialists to their card", () => {
    expect(routeIntent("what did the specialists say")).toBe("specialists");
    expect(routeIntent("show me the different viewpoints")).toBe("specialists");
  });
});

describe("resultIsArriving", () => {
  it("waits calmly for a finished review's result instead of showing the intake notes", async () => {
    const { resultIsArriving } = await import("@/lib/chat/stages");
    expect(resultIsArriving("complete", false, false)).toBe(true);
    expect(resultIsArriving("partial", false, false)).toBe(true);
    expect(resultIsArriving("complete", true, false)).toBe(false); // the result is here
    expect(resultIsArriving("complete", false, true)).toBe(false); // it never came: show what we have
    expect(resultIsArriving("processing", false, false)).toBe(false);
    expect(resultIsArriving("draft", false, false)).toBe(false);
  });
});
