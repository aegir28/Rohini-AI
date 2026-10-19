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

  it("names the deployment a demo on fictional data", () => {
    expect(BRAND.isDemo).toBe(true);
    expect(messages["banner.demo"]).toMatch(/fictional/i);
  });

  it.each([
    "app/welcome/page.tsx",
    "app/(public)/signup/page.tsx",
    "app/(public)/layout.tsx",
    "app/(app)/cases/[caseId]/report/page.tsx",
    "app/(app)/cases/[caseId]/analysis/evidence/page.tsx",
    "components/report/section-renderer.tsx",
    "components/medical/question-list.tsx",
    "components/layout/safety-banner.tsx",
  ])("%s carries no developer wording", (file) => {
    expect(BANNED.test(src(file)), file).toBe(false);
  });

  it("shows the mock-only controls only when no backend is configured", () => {
    // Every screen that offers a sample case, Skip ahead, the urgent-care demo button or the offline reset is guarded.
    expect(src("app/(app)/cases/new/page.tsx")).toMatch(/\{prototype && \(/);
    expect(src("app/(app)/profile/page.tsx")).toMatch(/\{prototype && \(/);
    expect(src("app/(app)/cases/[caseId]/analysis/page.tsx")).toMatch(/&& prototype \?/);
  });

  it("is called Agent Jenny everywhere the person can see it", () => {
    expect(BRAND.name).toBe("Agent Jenny");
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
