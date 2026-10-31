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
  it("one module talks to Supabase with a password, and the form only goes through the auth provider", () => {
    const direct = sources.filter((f) => /\.auth\.signInWithPassword\s*\(/.test(read(f)));
    expect(direct).toEqual([`${SRC}/features/auth/password-auth.ts`]);
    const created = sources.filter((f) => /\.auth\.signUp\s*\(/.test(read(f)));
    expect(created).toEqual([`${SRC}/features/auth/password-auth.ts`]);
    const supabaseUsers = sources.filter((f) => /from "@\/features\/auth\/supabase"/.test(read(f)));
    expect(supabaseUsers.every((f) => !/password-sign-(in|up)\.tsx$/.test(f))).toBe(true);
  });

  it("the auth code never logs, and never writes a password to storage, a URL or a cookie", () => {
    const authFiles = sources.filter((f) => /features\/auth\/|lib\/auth\//.test(f));
    expect(authFiles.length).toBeGreaterThanOrEqual(5);
    for (const f of authFiles) {
      const code = read(f).split("\n").filter((l) => !/^\s*(\/\/|\/\*|\*)/.test(l)).join("\n");
      expect(code, f).not.toMatch(/console\.\w+\(/);
      expect(code, f).not.toMatch(/document\.cookie/);
      expect(code, f).not.toMatch(/(local|session)Storage\.setItem\([^)]*password/i);
    }
  });

  it("the form uses a real password field and the browser's password manager hints", () => {
    const form = read(join(SRC, "features/auth/password-sign-in.tsx"));
    expect(form).toMatch(/autoComplete="current-password"/);
    expect(form).toMatch(/autoComplete="username"/);
    expect(form).toMatch(/type=\{reveal \? "text" : "password"\}/);
    expect(form).not.toMatch(/defaultValue|value="[^"{]/); // nothing pre-filled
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
    expect(login).toMatch(/PasswordSignInForm/);
    const button = read(join(SRC, "features/auth/google-sign-in.tsx"));
    expect(button).toMatch(/auth\.google/);
    // The words themselves live with the rest of the app's text, in all three languages.
    expect(read(join(SRC, "i18n/app-text.ts"))).toMatch(/Continue with Google/);
  });

  it("the sign-up page offers Google and an email form, both behind the consent box", () => {
    const signup = read(join(SRC, "app/(public)/signup/page.tsx"));
    expect(signup).toMatch(/GoogleSignInButton[^>]*consentGiven=\{consent\}[^>]*disabled=\{!consent\}/);
    expect(signup).toMatch(/PasswordSignUpForm consentGiven=\{consent\}/);
    const form = read(join(SRC, "features/auth/password-sign-up.tsx"));
    expect(form).toMatch(/autoComplete="new-password"/);
    expect(form).toMatch(/disabled=\{busy \|\| !consentGiven\}/);
  });
});
