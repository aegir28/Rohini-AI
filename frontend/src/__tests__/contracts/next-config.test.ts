import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import nextConfig, {
  appContentSecurityPolicy,
  contentSecurityPolicy,
  deployContext,
  landingCache,
  securityHeaders,
} from "../../../next.config";

const root = join(__dirname, "..", "..", "..");
const env = (e: Record<string, string>) => e as unknown as NodeJS.ProcessEnv;
const PUBLIC = env({
  NEXT_PUBLIC_API_BASE_URL: "https://api.example.com/",
  NEXT_PUBLIC_SUPABASE_URL: "https://abc.supabase.co",
});

describe("next.config output", () => {
  const config = readFileSync(join(root, "next.config.ts"), "utf8");
  it("is a static export only for the phone-app build", () => {
    const uses = config.match(/output\s*:\s*["']export["']/g) ?? [];
    expect(uses.length).toBe(1);
    expect(config).toMatch(/IS_APP\s*\?\s*\{\s*output\s*:\s*["']export["']/);
  });
  it("keeps the website development build free of static export and sends headers", async () => {
    expect(nextConfig.output).toBeUndefined();
    const rules = await nextConfig.headers!();
    expect(rules.map((r) => r.source)).toEqual(["/:path*", "/landing/:path*"]);
  });
});

describe("security headers", () => {
  it("keeps every header", () => {
    expect(securityHeaders.map((h) => h.key)).toEqual([
      "X-Content-Type-Options",
      "X-Frame-Options",
      "Referrer-Policy",
      "Permissions-Policy",
    ]);
  });
  it("caches the landing frames", () => {
    expect(landingCache).toContain("max-age=604800");
  });
});

describe("content security policy", () => {
  it("website: allows the Supabase storage host for images and the API/Supabase for connections", () => {
    const csp = contentSecurityPolicy(PUBLIC);
    expect(csp).toContain("img-src 'self' data: blob: https://abc.supabase.co");
    expect(csp).toContain("connect-src 'self' https://api.example.com https://abc.supabase.co");
    expect(csp).toContain("frame-ancestors 'none'");
    expect(csp).not.toContain("unsafe-eval");
  });
  it("app: no payment window, no eval, only the configured services", () => {
    const csp = appContentSecurityPolicy(PUBLIC);
    expect(csp).toContain("connect-src 'self' https://api.example.com https://abc.supabase.co");
    expect(csp).toContain("frame-src 'none'");
    expect(csp).not.toContain("razorpay");
    expect(csp).not.toContain("unsafe-eval");
  });
  it("the app target selects the app policy", () => {
    expect(contentSecurityPolicy({ ...PUBLIC, NEXT_PUBLIC_TARGET: "app" } as NodeJS.ProcessEnv)).toBe(
      appContentSecurityPolicy(PUBLIC),
    );
  });
});

describe("deploy context", () => {
  it("maps the host's variables to the names the app guard understands", () => {
    expect(deployContext(env({ VERCEL_ENV: "production" }))).toBe("production");
    expect(deployContext(env({ VERCEL_ENV: "preview" }))).toBe("deploy-preview");
    expect(deployContext(env({ VERCEL_ENV: "development" }))).toBe("local");
    expect(deployContext(env({}))).toBe("local");
    expect(deployContext(env({ CONTEXT: "production" }))).toBe("production");
  });
});
