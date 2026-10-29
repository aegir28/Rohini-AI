import { describe, expect, it } from "vitest";
import { guardRedirect } from "@/lib/auth/redirect";
import { requestPasswordReset, signInWithEmailPassword, signUpWithEmailPassword, updatePassword, type PasswordAuthClient } from "@/features/auth/password-auth";
import { startGoogleSignIn } from "@/features/auth/google-auth";
import type { AuthFailure } from "@/lib/auth/credentials";

// Obvious test constants: they are not credentials for anything.
const EMAIL = "reviewer@example.invalid";
const PASSWORD = "TEST-ONLY-not-a-real-password-1";

interface Calls {
  signUp: { email: string; password: string }[];
  password: { email: string; password: string }[];
  oauth: { provider: string; options: { redirectTo: string } }[];
}

function fakeClient(
  outcome: { error: AuthFailure | null } | Error,
  signUpSession: unknown | null = null,
): { client: PasswordAuthClient; calls: Calls } {
  const calls: Calls = { signUp: [], password: [], oauth: [] };
  const client: PasswordAuthClient = {
    auth: {
      async signInWithPassword(credentials) {
        calls.password.push(credentials);
        if (outcome instanceof Error) throw outcome;
        return outcome;
      },
      async signUp(credentials) {
        calls.signUp.push(credentials);
        if (outcome instanceof Error) throw outcome;
        return { data: { session: signUpSession }, error: outcome.error };
      },
    },
  };
  return { client, calls };
}

describe("auth redirect guards", () => {
  it("keeps a new signed-in user on home until consent is accepted", () => {
    expect(guardRedirect("authed", { consentedAt: null })).toBeNull();
    expect(guardRedirect("anon", null)).toBe("/login");
  });
});

describe("email and password sign-in", () => {
  it("signs in with valid credentials, sending the trimmed email and the untouched password", async () => {
    const { client, calls } = fakeClient({ error: null });
    expect(await signInWithEmailPassword(client, `  ${EMAIL} `, PASSWORD)).toEqual({ ok: true });
    expect(calls.password).toEqual([{ email: EMAIL, password: PASSWORD }]);
  });

  it("rejects wrong credentials with the same calm sentence", async () => {
    const { client } = fakeClient({ error: { code: "invalid_credentials", status: 400 } });
    const result = await signInWithEmailPassword(client, EMAIL, PASSWORD);
    expect(result).toEqual({ ok: false, message: expect.stringMatching(/incorrect/) });
  });

  it("does not call the service at all when the form is invalid", async () => {
    const { client, calls } = fakeClient({ error: null });
    const empty = await signInWithEmailPassword(client, "", "");
    const bad = await signInWithEmailPassword(client, "not-an-email", PASSWORD);
    expect(empty).toMatchObject({ ok: false, fields: { email: expect.any(String), password: expect.any(String) } });
    expect(bad).toMatchObject({ ok: false, fields: { email: expect.any(String) } });
    expect(calls.password).toHaveLength(0);
  });

  it("turns a thrown network error into a fixed message", async () => {
    const { client } = fakeClient(new Error(`fetch failed for ${EMAIL} with ${PASSWORD}`));
    const result = await signInWithEmailPassword(client, EMAIL, PASSWORD);
    expect(result.ok).toBe(false);
  });

  it("never returns the password or the provider's own text, whatever fails", async () => {
    const failures: ({ error: AuthFailure | null } | Error)[] = [
      { error: { code: "invalid_credentials", status: 400, message: `Invalid for ${EMAIL} / ${PASSWORD}` } as AuthFailure },
      { error: { code: "over_request_rate_limit", status: 429 } },
      { error: { name: "AuthRetryableFetchError", status: 0 } },
      new Error(`boom ${PASSWORD} ${EMAIL}`),
    ];
    for (const outcome of failures) {
      const { client } = fakeClient(outcome);
      const result = await signInWithEmailPassword(client, EMAIL, PASSWORD);
      const text = JSON.stringify(result);
      expect(text).not.toContain(PASSWORD);
      expect(text).not.toContain(EMAIL);
    }
  });
});

describe("password recovery", () => {
  it("asks for a code with the email only (no return address) and never reveals account existence", async () => {
    const { client, calls } = fakeClient({ error: null });
    const resetCalls: unknown[][] = [];
    client.auth.resetPasswordForEmail = async (...args: unknown[]) => { resetCalls.push(args); return { error: null }; };
    expect(await requestPasswordReset(client, ` ${EMAIL} `)).toBe("If an account exists for this email, we’ve sent a 6-digit code.");
    expect(resetCalls).toEqual([[EMAIL]]);
    expect(calls.password).toHaveLength(0);
  });

  it("gives the same answer when the service fails", async () => {
    const { client } = fakeClient({ error: null });
    client.auth.resetPasswordForEmail = async () => { throw new Error("down"); };
    expect(await requestPasswordReset(client, EMAIL)).toMatch(/6-digit code/);
  });

  it("returns a calm message when updating fails", async () => {
    const { client } = fakeClient({ error: null });
    client.auth.updateUser = async () => ({ error: { code: "expired", status: 401 } });
    expect(await updatePassword(client, "valid-test-password")).toEqual({ ok: false, message: expect.stringMatching(/start again with a new code/) });
  });

  it("refuses a short new password without calling the service", async () => {
    const { client } = fakeClient({ error: null });
    const calls: unknown[] = [];
    client.auth.updateUser = async (a) => { calls.push(a); return { error: null }; };
    expect(await updatePassword(client, "short")).toMatchObject({ ok: false, message: expect.stringContaining("12") });
    expect(calls).toHaveLength(0);
  });

  it("updates the password without exposing provider errors", async () => {
    const { client } = fakeClient({ error: null });
    client.auth.updateUser = async () => ({ error: null });
    expect(await updatePassword(client, "valid-test-password")).toEqual({ ok: true });
  });
});

describe("Google sign-in (website build only) is unchanged", () => {
  it("starts the OAuth flow with the Google provider and returns to /home", async () => {
    const oauth: unknown[] = [];
    await startGoogleSignIn({ auth: { signInWithOAuth: async (options) => { oauth.push(options); return {}; }, exchangeCodeForSession: async () => ({}) } }, "https://app.example.invalid");
    expect(oauth).toEqual([{ provider: "google", options: { redirectTo: "https://app.example.invalid/home" } }]);
  });
});

describe("email and password sign-up", () => {
  const LONG = "TEST-ONLY passphrase for sign up 1";

  it("creates an account and asks for confirmation when no session comes back", async () => {
    const { client, calls } = fakeClient({ error: null }, null);
    expect(await signUpWithEmailPassword(client, ` ${EMAIL} `, LONG, true)).toEqual({
      ok: true,
      needsConfirmation: true,
    });
    expect(calls.signUp).toEqual([{ email: EMAIL, password: LONG }]);
  });

  it("does not ask for confirmation when the project signs the person in at once", async () => {
    const { client } = fakeClient({ error: null }, { access_token: "x" });
    expect(await signUpWithEmailPassword(client, EMAIL, LONG, true)).toEqual({ ok: true, needsConfirmation: false });
  });

  it("sends nothing until the form is valid, the password is long enough and consent is ticked", async () => {
    const { client, calls } = fakeClient({ error: null });
    const short = await signUpWithEmailPassword(client, EMAIL, "short", true);
    const noConsent = await signUpWithEmailPassword(client, EMAIL, LONG, false);
    const badMail = await signUpWithEmailPassword(client, "nope", LONG, true);
    expect(short).toMatchObject({ ok: false, fields: { password: expect.stringContaining("12") } });
    expect(noConsent).toMatchObject({ ok: false, fields: { consent: expect.any(String) } });
    expect(badMail).toMatchObject({ ok: false, fields: { email: expect.any(String) } });
    expect(calls.signUp).toHaveLength(0);
  });

  it("explains failures without saying whether an address already has an account, or echoing secrets", async () => {
    const failures: ({ error: AuthFailure | null } | Error)[] = [
      { error: { code: "user_already_exists", status: 422 } },
      { error: { code: "weak_password", status: 422 } },
      { error: { code: "signup_disabled", status: 422 } },
      { error: { code: "over_email_send_rate_limit", status: 429 } },
      new Error(`boom ${LONG} ${EMAIL}`),
    ];
    const texts: string[] = [];
    for (const outcome of failures) {
      const { client } = fakeClient(outcome);
      const result = await signUpWithEmailPassword(client, EMAIL, LONG, true);
      expect(result.ok).toBe(false);
      const text = JSON.stringify(result);
      expect(text).not.toContain(LONG);
      expect(text).not.toContain(EMAIL);
      texts.push(text);
    }
    expect(texts[0]).not.toMatch(/already (exists|registered|in use|taken)/i);
  });
});
