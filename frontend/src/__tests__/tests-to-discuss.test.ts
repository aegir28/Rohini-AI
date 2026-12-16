import { describe, expect, it } from "vitest";

import { CaseItemSchema, testsToDiscuss, untranslated } from "@/domain/case-report";

const item = CaseItemSchema.parse({
  text: {
    en: "Ask your doctor whether an ECG is needed.",
    simple: "Ask your doctor whether an ECG is needed.",
    hi: "डॉक्टर से पूछें कि क्या ईसीजी की ज़रूरत है।",
    hinglish: "Ask your doctor whether an ECG is needed.",
    translated: false,
  },
  evidence: ["sym_01"],
  badge: null,
});

describe("tests to discuss", () => {
  it("shows the registry's Hindi line to a Hindi reader and English otherwise", () => {
    expect(testsToDiscuss({ tests_to_discuss: [item] }, "hi")).toEqual(["डॉक्टर से पूछें कि क्या ईसीजी की ज़रूरत है।"]);
    expect(testsToDiscuss({ tests_to_discuss: [item] }, "en")).toEqual(["Ask your doctor whether an ECG is needed."]);
  });

  it("does not call a line with its own Hindi untranslated", () => {
    expect(untranslated(item.text, "hi")).toBe(false);
    expect(untranslated(item.text, "hinglish")).toBe(true);
  });
});
