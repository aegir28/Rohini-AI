import { describe, expect, it } from "vitest";
import { friendlyAuthError, GENERIC_SIGN_IN_ERROR, MAX_EMAIL_CHARS, MAX_PASSWORD_CHARS, validateCredentials } from "@/lib/auth/credentials";
import { guardRedirect } from "@/lib/auth/redirect";

describe("sign-in validation", () => {
  it("accepts a normal address and any non-empty password", () => {
    expect(validateCredentials("reviewer@example.org", "x")).toEqual({});
    expect(validateCredentials("  reviewer@example.org  ", "a long passphrase with spaces ")).toEqual({});
  });

  it("asks for the missing field", () => {
    expect(validateCredentials("", "")).toEqual({ email: "Enter your email address.", password: "Enter your password." });
    expect(validateCredentials("   ", "pw").email).toBe("Enter your email address.");
    expect(validateCredentials("a@b.co", "").password).toBe("Enter your password.");
  });

  it.each(["no-at-sign", "a@b", "a b@c.de", "@c.de", "a@", "a@@b.co"])("rejects the address %j", (bad) => {
    expect(validateCredentials(bad, "pw").email).toBe("That doesn’t look like an email address.");
  });

  it("bounds the length of both fields", () => {
    expect(validateCredentials(`${"a".repeat(MAX_EMAIL_CHARS)}@b.co`, "pw").email).toBeDefined();
    expect(validateCredentials("a@b.co", "p".repeat(MAX_PASSWORD_CHARS + 1)).password).toBe("That password is too long.");
    expect(validateCredentials("a@b.co", "p".repeat(MAX_PASSWORD_CHARS))).toEqual({});
  });

  it("never trims a password: leading and trailing spaces are part of it", () => {
    expect(validateCredentials("a@b.co", "   ")).toEqual({});
  });
});

describe("failure wording", () => {
  it.each([
    [{ code: "invalid_credentials", status: 400 }, /incorrect/],
    [{ status: 400 }, /incorrect/],
    [{ code: "email_not_confirmed", status: 400 }, /confirm your email first/],
    [{ code: "over_request_rate_limit", status: 429 }, /Too many attempts/],
    [{ status: 429 }, /Too many attempts/],
    [{ code: "email_provider_disabled", status: 422 }, /Continue with Google/],
    [{ code: "user_banned" }, /isn’t available/],
    [{ name: "AuthRetryableFetchError", status: 0 }, /Starting Agent Jenny/],
    [{ status: 503 }, /Starting Agent Jenny/],
  ])("%j", (failure, expected) => {
    expect(friendlyAuthError(failure)).toMatch(expected);
  });

  it("falls back to one generic sentence", () => {
    expect(friendlyAuthError(undefined)).toBe(GENERIC_SIGN_IN_ERROR);
    expect(friendlyAuthError({ code: "something_new", status: 418 })).toBe(GENERIC_SIGN_IN_ERROR);
  });

  it("does not reveal which field was wrong", () => {
    const text = friendlyAuthError({ code: "invalid_credentials", status: 400 });
    expect(text).not.toMatch(/no (such )?(user|account)|unknown|not found|wrong password|incorrect password/i);
  });
});

describe("who may stay on a signed-in screen", () => {
  it("sends a visitor who is not signed in to the sign-in page", () => {
    expect(guardRedirect("anon", null)).toBe("/login");
  });
  it("keeps a signed-in person who has not consented on the app so home can show consent", () => {
    expect(guardRedirect("authed", { consentedAt: null })).toBeNull();
  });
  it("lets a consented person stay, and waits while the session is being read", () => {
    expect(guardRedirect("authed", { consentedAt: "2026-10-06T00:00:00Z" })).toBeNull();
    expect(guardRedirect("loading", null)).toBeNull();
  });
});
