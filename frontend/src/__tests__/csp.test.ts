import { describe, expect, it } from "vitest";
import { contentSecurityPolicy } from "../../next.config";

describe("content security policy", () => {
  const csp = contentSecurityPolicy({
    NEXT_PUBLIC_API_BASE_URL: "https://api.example.test/v1",
    NEXT_PUBLIC_SUPABASE_URL: "https://proj.supabase.example.test",
  } as unknown as NodeJS.ProcessEnv);
  const directive = (name: string) => csp.split("; ").find((d) => d.startsWith(name + " "))!;

  it("allows connections only to itself, the configured API, the auth project and the payment window", () => {
    expect(directive("connect-src")).toBe(
      "connect-src 'self' https://api.example.test https://proj.supabase.example.test https://api.razorpay.com https://lumberjack.razorpay.com https://checkout.razorpay.com",
    );
  });
  it("lets pictures load from the storage project (signed X-ray and photo addresses) and the payment window", () => {
    expect(directive("img-src")).toBe("img-src 'self' data: blob: https://proj.supabase.example.test https://*.razorpay.com");
  });
  it("lets only Razorpay's own script and frame in, for buying credits", () => {
    expect(directive("script-src")).toBe("script-src 'self' 'unsafe-inline' https://checkout.razorpay.com");
    expect(directive("frame-src")).toBe("frame-src https://api.razorpay.com https://checkout.razorpay.com");
  });
  it("forbids eval, plugins, framing, foreign forms and a changed base", () => {
    expect(csp).not.toContain("unsafe-eval");
    expect(directive("object-src")).toBe("object-src 'none'");
    expect(directive("frame-ancestors")).toBe("frame-ancestors 'none'");
    expect(directive("form-action")).toBe("form-action 'self' https://api.razorpay.com");
    expect(directive("base-uri")).toBe("base-uri 'self'");
  });
  it("never allows a wildcard source", () => {
    expect(csp).not.toMatch(/\s\*(\s|;|$)/);
  });
  it("ignores a malformed or missing URL instead of widening the policy", () => {
    const c = contentSecurityPolicy({ NEXT_PUBLIC_API_BASE_URL: "not a url" } as unknown as NodeJS.ProcessEnv);
    expect(c).toContain("connect-src 'self'");
    expect(c).not.toContain("not a url");
  });
});
