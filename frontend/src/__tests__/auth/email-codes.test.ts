import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import {
  resendSignUpCode,
  signUpWithEmailPassword,
  verifyRecoveryCode,
  verifySignUpCode,
  type PasswordAuthClient,
} from "@/features/auth/password-auth";
import { friendlyCodeError, normalizeCode, validateNewPassword } from "@/lib/auth/credentials";

// Obvious test constants: they are not credentials for anything.
const EMAIL = "reviewer@example.invalid";
const PASSWORD = "TEST-ONLY passphrase for codes 1";

function client(over: Partial<PasswordAuthClient["auth"]> = {}) {
  const seen: { verify: unknown[]; resend: unknown[]; signUp: unknown[]; reset: unknown[][] } = { verify: [], resend: [], signUp: [], reset: [] };
  const c: PasswordAuthClient = {
    auth: {
      async signInWithPassword() { return { error: null }; },
      
      async signUp(args) { seen.signUp.push(args); return { data: { session: null }, error: null }; },
      async verifyOtp(args) { seen.verify.push(args); return { error: null }; },
      async resend(args) { seen.resend.push(args); return { error: null }; },
      async resetPasswordForEmail(...args: unknown[]) { seen.reset.push(args); return { error: null }; },
      ...over,
    },
  };
  return { c, seen };
}

describe("the 6-digit code", () => {
  it("keeps only digits, at most six", () => {
    expect(normalizeCode("123 456")).toBe("123456");
    expect(normalizeCode("12-34-56-78")).toBe("123456");
    expect(normalizeCode("abc")).toBe("");
  });

  it("confirms a new account with verifyOtp type signup, trimming the email", async () => {
    const { c, seen } = client();
    expect(await verifySignUpCode(c, ` ${EMAIL} `, "123 456")).toEqual({ ok: true });
    expect(seen.verify).toEqual([{ email: EMAIL, token: "123456", type: "signup" }]);
  });

  it("checks a reset code with verifyOtp type recovery", async () => {
    const { c, seen } = client();
    expect(await verifyRecoveryCode(c, EMAIL, "654321")).toEqual({ ok: true });
    expect(seen.verify).toEqual([{ email: EMAIL, token: "654321", type: "recovery" }]);
  });

  it("does not call the service for a code that is not 6 digits", async () => {
    const { c, seen } = client();
    const result = await verifySignUpCode(c, EMAIL, "12345");
    expect(result).toEqual({ ok: false, message: expect.stringContaining("6-digit") });
    expect(seen.verify).toHaveLength(0);
  });

  it("says one calm thing for a wrong or expired code, without codes or the provider's text", async () => {
    const { c } = client({ verifyOtp: async () => ({ error: { code: "otp_expired", status: 403, message: `Token for ${EMAIL} has expired` } as never }) });
    const result = await verifySignUpCode(c, EMAIL, "123456");
    expect(result).toEqual({ ok: false, message: friendlyCodeError({ code: "otp_expired" }) });
    const text = JSON.stringify(result);
    expect(text).not.toMatch(/otp_expired|403/);
    expect(text).not.toContain(EMAIL);
  });

  it("turns a thrown network error into a calm sentence", async () => {
    const { c } = client({ verifyOtp: async () => { throw new Error(`boom ${EMAIL}`); } });
    const result = await verifyRecoveryCode(c, EMAIL, "123456");
    expect(result.ok).toBe(false);
    expect(JSON.stringify(result)).not.toContain(EMAIL);
  });

  it("asks for a new confirmation code with resend type signup", async () => {
    const { c, seen } = client();
    expect(await resendSignUpCode(c, ` ${EMAIL} `)).toEqual({ ok: true });
    expect(seen.resend).toEqual([{ type: "signup", email: EMAIL }]);
  });

  it("explains a rate limit gently", async () => {
    const { c } = client({ resend: async () => ({ error: { code: "over_email_send_rate_limit", status: 429 } }) });
    expect(await resendSignUpCode(c, EMAIL)).toEqual({ ok: false, message: expect.stringMatching(/wait a minute/) });
  });
});

describe("a new password after a reset", () => {
  it("needs 12 or more characters and a matching second entry", () => {
    expect(validateNewPassword("short", "short")).toMatch(/12/);
    expect(validateNewPassword("twelve chars!", "different one!")).toMatch(/don’t match/);
    expect(validateNewPassword("twelve chars!", "twelve chars!")).toBeNull();
  });
});

describe("no return address is ever sent", () => {
  it("sign-up sends only the email and password", async () => {
    const { c, seen } = client();
    await signUpWithEmailPassword(c, EMAIL, PASSWORD, true);
    expect(seen.signUp).toEqual([{ email: EMAIL, password: PASSWORD }]);
    expect(JSON.stringify(seen.signUp)).not.toMatch(/redirect|http/i);
  });

  it("asking for a reset code sends only the email", async () => {
    const { c, seen } = client();
    const { requestPasswordReset } = await import("@/features/auth/password-auth");
    await requestPasswordReset(c, EMAIL);
    expect(seen.reset).toEqual([[EMAIL]]);
  });

  it("the sign-up, confirmation, reset and client code has no redirect or origin in it", () => {
    const dir = join(process.cwd(), "src", "features", "auth");
    const files = readdirSync(dir).filter((f) => !f.startsWith("google") && !f.startsWith("auth-context") && /\.(ts|tsx)$/.test(f));
    expect(files).toEqual(expect.arrayContaining(["password-auth.ts", "password-recovery.tsx", "password-sign-up.tsx", "email-code-form.tsx", "supabase.ts"]));
    for (const f of files) {
      const code = readFileSync(join(dir, f), "utf8").split("\n").filter((l) => !/^\s*(\/\/|\/\*|\*)/.test(l)).join("\n");
      expect(code, f).not.toMatch(/emailRedirectTo|redirectTo|window\.location\.origin/);
    }
  });
});
