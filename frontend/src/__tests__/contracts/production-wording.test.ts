import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { en as messages } from "@/i18n/en";
import { BRAND } from "@/config/brand";

/**
 * What a real tester sees must not talk about a "prototype", a "mock", a "fixture" or "skip ahead". Those words belong
 * only to the offline developer mode (screens guarded by `prototype`, which is null when a backend is configured).
 */
const BANNED = /prototype|\bmock\b|fixture|skip ahead/i;
const src = (p: string) => readFileSync(fileURLToPath(new URL(`../../${p}`, import.meta.url)), "utf8");

describe("production-visible wording", () => {
  it("has no developer wording in the shared messages", () => {
    for (const [key, value] of Object.entries(messages)) expect(BANNED.test(String(value)), `${key}: ${value}`).toBe(false);
  });

  it("never calls the product a demo in the shared messages or the public pages", () => {
    const DEMO = /\bdemo\b|fictional|synthetic|simulated/i;
    for (const [key, value] of Object.entries(messages)) expect(DEMO.test(String(value)), `${key}: ${value}`).toBe(false);
    expect(BRAND.tagline).not.toMatch(DEMO);
    expect(BRAND.description).not.toMatch(DEMO);
    for (const file of ["app/(public)/layout.tsx", "content/public-pages.ts"]) expect(DEMO.test(src(file)), file).toBe(false);
  });

  it.each([
    "v2/screens/onboarding.tsx",
    "v2/screens/chat.tsx",
    "v2/screens/analysis.tsx",
    "v2/screens/report.tsx",
    "v2/screens/ask.tsx",
    "v2/screens/settings.tsx",
    "v2/ui/shell.tsx",
  ])("%s carries no developer wording a patient could see", (file) => {
    // The one allowed use of the word is the mode switch in code (`=== "mock"`), which is never rendered.
    const visible = src(file).replace(/["']mock["']/g, "").split("\n").filter((l) => !/^\s*(\/\/|\/\*|\*)/.test(l)).join("\n");
    expect(BANNED.test(visible), file).toBe(false);
  });

  it("is called Rohini AI everywhere the person can see it", () => {
    expect(BRAND.name).toBe("Rohini AI");
    const root = fileURLToPath(new URL("../../", import.meta.url));
    const walk = (dir: string): string[] =>
      readdirSync(dir).flatMap((f) => {
        const p = join(dir, f);
        return statSync(p).isDirectory() ? (f === "__tests__" ? [] : walk(p)) : /\.(tsx?|css)$/.test(f) ? [p] : [];
      });
    const stale = walk(root).filter((f) => /Advisor ?AI/.test(readFileSync(f, "utf8")));
    expect(stale).toEqual([]);
    for (const value of Object.values(messages)) expect(String(value)).not.toMatch(/Advisor ?AI/);
  });
});
