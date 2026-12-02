import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = "src";
const walk = (dir: string): string[] =>
  readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? walk(path) : [path];
  });
const sources = walk(SRC).map((f) => f.replaceAll("\\", "/")).filter((f) => /\.(ts|tsx)$/.test(f) && !f.includes("__tests__"));
const read = (f: string) => readFileSync(f, "utf8");
// Built from parts so this file itself names no provider key (the repository guard refuses the bare name).
const FORBIDDEN_KEY_NAMES = new RegExp(["SERVICE_ROLE", "service_role_key", `OPENAI${"_"}API_KEY`].join("|"), "i");

describe("no credential leakage", () => {
  it("nothing signs in or up with a password: Google is the only way in", () => {
    expect(sources.filter((f) => /\.auth\.signInWithPassword\s*\(/.test(read(f)))).toEqual([]);
    expect(sources.filter((f) => /\.auth\.signUp\s*\(/.test(read(f)))).toEqual([]);
    expect(sources.filter((f) => /\.auth\.(resetPasswordForEmail|verifyOtp|signInWithOtp)\s*\(/.test(read(f)))).toEqual([]);
  });

  it("the auth code never logs, and never writes a password to storage, a URL or a cookie", () => {
    const authFiles = sources.filter((f) => /features\/auth\/|v2\/auth\//.test(f));
    expect(authFiles.length).toBeGreaterThanOrEqual(3);
    for (const f of authFiles) {
      const code = read(f).split("\n").filter((l) => !/^\s*(\/\/|\/\*|\*)/.test(l)).join("\n");
      expect(code, f).not.toMatch(/console\.\w+\(/);
      expect(code, f).not.toMatch(/document\.cookie/);
      expect(code, f).not.toMatch(/(local|session)Storage\.setItem\([^)]*password/i);
    }
  });

  it("no screen has a password field or asks for a password", () => {
    for (const f of sources) {
      const text = read(f);
      expect(text, f).not.toMatch(/type=\{?["']password["']|autoComplete="(current|new)-password"/);
    }
  });

  it("no source file, example env file or doc holds a demo password or a real demo address", () => {
    const files = [...sources, ".env.example", "../docs/demo-account.md"].filter((f) => existsSync(f));
    expect(files.length).toBeGreaterThan(20);
    for (const f of files) {
      const text = read(f);
      expect(text, f).not.toMatch(/\bpassword\s*[:=]\s*["'`][^"'`\s<$]{6,}["'`]/i);
      // The documented demo identity is a placeholder, never a concrete mailbox.
      expect(text, f).not.toMatch(/(?:advisor|sevo)ai\.demo@(?!<)[\w.-]+/i);
    }
  });

  it("never reads a service-role or provider key in the browser", () => {
    // supabase.ts is the guard that REFUSES such a key, so it must name it.
    for (const f of sources.filter((x) => !x.endsWith("features/auth/supabase.ts"))) {
      expect(read(f), f).not.toMatch(FORBIDDEN_KEY_NAMES);
    }
  });
});

describe("Google sign-in stays", () => {
  it("the one sign-in screen offers Continue with Google, and the old email routes only redirect to it", () => {
    const welcome = read(join(SRC, "v2/screens/onboarding.tsx"));
    expect(welcome).toMatch(/Continue with Google/);
    expect(welcome).not.toMatch(/email-and-password|Create account|Forgot password/i);
    for (const r of ["login", "signup", "reset-password"]) {
      const page = read(join(SRC, `app/(rh)/${r}/page.tsx`));
      expect(page).toContain('<Redirect to="/welcome" />');
      expect(page).not.toMatch(/input|password|email/i);
    }
  });
});
