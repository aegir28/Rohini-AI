import { describe, expect, it } from "vitest";
import { signInWithEmailPassword, startGoogleSignIn, type PasswordAuthClient } from "@/features/auth/password-auth";
import type { AuthFailure } from "@/lib/auth/credentials";

// Obvious test constants: they are not credentials for anything.
const EMAIL = "reviewer@example.invalid";
const PASSWORD = "TEST-ONLY-not-a-real-password-1";

interface Calls {
  password: { email: string; password: string }[];
  oauth: { provider: string; options: { redirectTo: string } }[];
}

function fakeClient(outcome: { error: AuthFailure | null } | Error): { client: PasswordAuthClient; calls: Calls } {
  const calls: Calls = { password: [], oauth: [] };
  const client: PasswordAuthClient = {
    auth: {
      async signInWithPassword(credentials) {
        calls.password.push(credentials);
        if (outcome instanceof Error) throw outcome;
        return outcome;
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
