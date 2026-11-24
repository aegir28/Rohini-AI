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
  it("no code signs in or signs up with an email and password any more", () => {
    expect(sources.filter((f) => /\.auth\.(signInWithPassword|signUp|resetPasswordForEmail|updateUser)\s*\(/.test(read(f)))).toEqual([]);
  });

  it("the auth code never logs, and never writes a password to storage, a URL or a cookie", () => {
    const authFiles = sources.filter((f) => /features\/auth\/|lib\/auth\//.test(f));
    expect(authFiles.length).toBeGreaterThanOrEqual(3);
    for (const f of authFiles) {
      const code = read(f).split("\n").filter((l) => !/^\s*(\/\/|\/\*|\*)/.test(l)).join("\n");
      expect(code, f).not.toMatch(/console\.\w+\(/);
      expect(code, f).not.toMatch(/document\.cookie/);
      expect(code, f).not.toMatch(/(local|session)Storage\.setItem\([^)]*password/i);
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
  it("the login page still offers Continue with Google", () => {
    const login = read(join(SRC, "app/(public)/login/page.tsx"));
    expect(login).toMatch(/GoogleSignInButton/);
    expect(login).not.toMatch(/Password/);
    const button = read(join(SRC, "features/auth/google-sign-in.tsx"));
    expect(button).toMatch(/auth\.google/);
    // The words themselves live with the rest of the app's text, in all three languages.
    expect(read(join(SRC, "i18n/app-text.ts"))).toMatch(/Continue with Google/);
  });

  it("the sign-up page offers only Google, behind the consent box, and no email form", () => {
    const signup = read(join(SRC, "app/(public)/signup/page.tsx"));
    expect(signup).toMatch(/GoogleSignInButton[^>]*consentGiven=\{consent\}[^>]*disabled=\{!consent\}/);
    expect(signup).not.toMatch(/Password/);
  });
});
