import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { contentSecurityPolicy, deployContext, landingCache, securityHeaders } from "../../../next.config";

const root = join(__dirname, "..", "..", "..");

describe("vercel.json", () => {
  const cfg = JSON.parse(readFileSync(join(root, "vercel.json"), "utf8"));
  it("is a Next.js project built with npm", () => {
    expect(cfg.framework).toBe("nextjs");
    expect(cfg.buildCommand).toBe("npm run build");
    expect(cfg.outputDirectory).toBeUndefined();
    expect(JSON.stringify(cfg)).not.toMatch(/NEXT_PUBLIC_[A-Z_]+"?\s*:\s*"[^"]+"/);
  });
});

describe("headers live in next.config (same on Netlify and Vercel)", () => {
  it("keeps every header netlify.toml had", () => {
    const keys = securityHeaders.map((h) => h.key);
    expect(keys).toEqual(["X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy", "Permissions-Policy"]);
  });
  it("allows the Supabase storage host for images and the API/Supabase for connections", () => {
    const csp = contentSecurityPolicy({
      NEXT_PUBLIC_API_BASE_URL: "https://api.example.com/",
      NEXT_PUBLIC_SUPABASE_URL: "https://abc.supabase.co",
    } as unknown as NodeJS.ProcessEnv);
    expect(csp).toContain("img-src 'self' data: blob: https://abc.supabase.co");
    expect(csp).toContain("connect-src 'self' https://api.example.com https://abc.supabase.co");
    expect(csp).toContain("frame-ancestors 'none'");
    expect(csp).not.toContain("unsafe-eval");
  });
  it("caches the landing frames", () => {
    expect(landingCache).toContain("max-age=604800");
  });
});

describe("deploy context on Vercel", () => {
  it("maps VERCEL_ENV to the names the app guard understands", () => {
    const env = (e: Record<string, string>) => e as unknown as NodeJS.ProcessEnv;
    expect(deployContext(env({ VERCEL_ENV: "production" }))).toBe("production");
    expect(deployContext(env({ VERCEL_ENV: "preview" }))).toBe("deploy-preview");
    expect(deployContext(env({ VERCEL_ENV: "development" }))).toBe("local");
    expect(deployContext(env({}))).toBe("local");
    expect(deployContext(env({ CONTEXT: "production" }))).toBe("production");
  });
});
