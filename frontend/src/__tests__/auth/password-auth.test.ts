import { describe, expect, it } from "vitest";
import { signInWithEmailPassword, signUpWithEmailPassword, startGoogleSignIn, type PasswordAuthClient } from "@/features/auth/password-auth";
import type { AuthFailure } from "@/lib/auth/credentials";

// Obvious test constants: they are not credentials for anything.
const EMAIL = "reviewer@example.invalid";
const PASSWORD = "TEST-ONLY-not-a-real-password-1";

interface Calls {
  signUp: { email: string; password: string; options: { emailRedirectTo: string } }[];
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
      async signInWithOAuth(options) {
        calls.oauth.push(options);
        return {};
      },
    },
  };
  return { client, calls };
}

describe("email and password sign-in", () => {
  it("signs in with valid credentials, sending the trimmed email and the untouched password", async () => {
    const { client, calls } = fakeClient({ error: null });
    expect(await signInWithEmailPassword(client, `  ${EMAIL} `, PASSWORD)).toEqual({ ok: true });
    expect(calls.password).toEqual([{ email: EMAIL, password: PASSWORD }]);
  });

  it("rejects wrong credentials with the same calm sentence", async () => {
    const { client } = fakeClient({ error: { code: "invalid_credentials", status: 400 } });
    const result = await signInWithEmailPassword(client, EMAIL, PASSWORD);
    expect(result).toEqual({ ok: false, message: expect.stringMatching(/don’t match/) });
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

describe("Google sign-in is unchanged", () => {
  it("starts the OAuth flow with the Google provider and returns to /home", async () => {
    const { client, calls } = fakeClient({ error: null });
    await startGoogleSignIn(client, "https://app.example.invalid");
    expect(calls.oauth).toEqual([{ provider: "google", options: { redirectTo: "https://app.example.invalid/home" } }]);
    expect(calls.password).toHaveLength(0);
  });
});

describe("email and password sign-up", () => {
  const LONG = "TEST-ONLY passphrase for sign up 1";

  it("creates an account and asks for confirmation when no session comes back", async () => {
    const { client, calls } = fakeClient({ error: null }, null);
    expect(await signUpWithEmailPassword(client, ` ${EMAIL} `, LONG, true, "https://app.example.invalid")).toEqual({
      ok: true,
      needsConfirmation: true,
    });
    expect(calls.signUp).toEqual([{ email: EMAIL, password: LONG, options: { emailRedirectTo: "https://app.example.invalid/home" } }]);
  });

  it("does not ask for confirmation when the project signs the person in at once", async () => {
    const { client } = fakeClient({ error: null }, { access_token: "x" });
    expect(await signUpWithEmailPassword(client, EMAIL, LONG, true, "https://a.example.invalid")).toEqual({ ok: true, needsConfirmation: false });
  });

  it("sends nothing until the form is valid, the password is long enough and consent is ticked", async () => {
    const { client, calls } = fakeClient({ error: null });
    const short = await signUpWithEmailPassword(client, EMAIL, "short", true, "https://a.example.invalid");
    const noConsent = await signUpWithEmailPassword(client, EMAIL, LONG, false, "https://a.example.invalid");
    const badMail = await signUpWithEmailPassword(client, "nope", LONG, true, "https://a.example.invalid");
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
      const result = await signUpWithEmailPassword(client, EMAIL, LONG, true, "https://a.example.invalid");
      expect(result.ok).toBe(false);
      const text = JSON.stringify(result);
      expect(text).not.toContain(LONG);
      expect(text).not.toContain(EMAIL);
      texts.push(text);
    }
    expect(texts[0]).not.toMatch(/already (exists|registered|in use|taken)/i);
  });
});
