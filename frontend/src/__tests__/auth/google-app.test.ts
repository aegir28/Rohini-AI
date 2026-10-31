import { describe, expect, it } from "vitest";
import { APP_AUTH_REDIRECT, finishAppGoogleSignIn, startAppGoogleSignIn, type GoogleAuthClient } from "@/features/auth/google-auth";

const client = (over: Partial<GoogleAuthClient["auth"]> = {}) => {
  const calls: unknown[] = [];
  const c: GoogleAuthClient = {
    auth: {
      signInWithOAuth: async (o) => {
        calls.push(o);
        return { data: { url: "https://proj.supabase.example/auth/v1/authorize?provider=google" } };
      },
      exchangeCodeForSession: async (code) => {
        calls.push({ code });
        return {};
      },
      ...over,
    },
  };
  return { c, calls };
};

describe("Google sign-in in the phone app", () => {
  it("asks for the address to open in the phone's browser and returns to the app's own link", async () => {
    const { c, calls } = client();
    expect(await startAppGoogleSignIn(c)).toBe("https://proj.supabase.example/auth/v1/authorize?provider=google");
    expect(calls).toEqual([{ provider: "google", options: { redirectTo: APP_AUTH_REDIRECT, skipBrowserRedirect: true } }]);
    expect(APP_AUTH_REDIRECT).toBe("ai.rohini.app://auth/callback");
  });

  it("gives nothing to open when the address could not be made", async () => {
    expect(await startAppGoogleSignIn(client({ signInWithOAuth: async () => ({ error: new Error("x") }) }).c)).toBeNull();
  });

  it("finishes by exchanging the code in the returned link", async () => {
    const { c, calls } = client();
    expect(await finishAppGoogleSignIn(c, `${APP_AUTH_REDIRECT}?code=abc123`)).toBe(true);
    expect(calls).toEqual([{ code: "abc123" }]);
  });

  it("does nothing with a link that has no code, or is not a link", async () => {
    const { c, calls } = client();
    expect(await finishAppGoogleSignIn(c, `${APP_AUTH_REDIRECT}?error=access_denied`)).toBe(false);
    expect(await finishAppGoogleSignIn(c, "not a link")).toBe(false);
    expect(calls).toEqual([]);
  });

  it("is false when the exchange is refused", async () => {
    expect(await finishAppGoogleSignIn(client({ exchangeCodeForSession: async () => ({ error: new Error("bad") }) }).c, `${APP_AUTH_REDIRECT}?code=x`)).toBe(false);
  });
});
