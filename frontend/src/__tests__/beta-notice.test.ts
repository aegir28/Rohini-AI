import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { betaNotice } from "@/i18n/beta-text";

describe("beta notice", () => {
  it("is one short line in all three languages", () => {
    expect(betaNotice("en")).toBe("Beta: please don't upload real medical records yet.");
    for (const l of ["en", "hi", "hinglish"] as const) expect(betaNotice(l).length).toBeLessThan(80);
    expect(betaNotice("hi")).not.toBe(betaNotice("en"));
    expect(betaNotice("hinglish")).not.toBe(betaNotice("en"));
  });
  it("is shown on the start screen and the sign-in page", () => {
    for (const f of ["src/components/chat/chat-home.tsx", "src/app/(public)/login/page.tsx"])
      expect(readFileSync(f, "utf8")).toContain("betaNotice(");
  });
});
