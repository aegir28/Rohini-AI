import { describe, expect, it } from "vitest";
import { deployContext, effectiveApiMode, effectiveAuthMode, isNonProductionDeploy, mayUseConfiguredServices } from "@/lib/environment";

describe("a preview never reaches the shared services", () => {
  it.each(["deploy-preview", "branch-deploy", "dev", "something-new"])("%s uses sample data even with production variables", (ctx) => {
    expect(effectiveApiMode("http", ctx)).toBe("mock");
    expect(effectiveAuthMode("supabase", ctx)).toBe("mock");
    expect(mayUseConfiguredServices(ctx)).toBe(false);
    expect(isNonProductionDeploy(ctx)).toBe(true);
  });

  it.each(["production", "local"])("%s honours its configured services", (ctx) => {
    expect(effectiveApiMode("http", ctx)).toBe("http");
    expect(effectiveAuthMode("supabase", ctx)).toBe("supabase");
  });

  it("falls back to mock when nothing is configured, and to local when the context is unknown", () => {
    expect(effectiveApiMode(undefined, "production")).toBe("mock");
    expect(effectiveAuthMode(undefined, "production")).toBe("mock");
    expect(deployContext(undefined)).toBe("local");
    expect(deployContext("")).toBe("local");
  });
});
