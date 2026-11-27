// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const h = vi.hoisted(() => ({ language: "en" as "en" | "hi" | "hinglish" }));
vi.mock("next/link", () => ({ default: ({ href, children, replace, ...rest }: { href: string; children: React.ReactNode; replace?: boolean }) => <a href={href} data-r={replace ? "1" : undefined} {...rest}>{children}</a> }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: () => undefined, push: () => undefined }) }));
vi.mock("@/features/auth/auth-context", () => ({ useAuth: () => ({ status: "anon", mode: "supabase", signIn: () => undefined, signInWithGoogle: async () => undefined }) }));
vi.mock("@/features/family/language", () => ({ useUiLang: () => h.language }));
vi.mock("@/components/layout/wake-backend", () => ({ WakeBackend: () => null }));

import LoginPage from "@/app/(public)/login/page";
import SignupPage from "@/app/(public)/signup/page";
import { ta } from "@/i18n/app-text";

afterEach(cleanup);

const PASSWORD_WORDS = /password|पासवर्ड|forgot|ईमेल से|with email|email se/i;

describe.each([["en"], ["hi"], ["hinglish"]] as const)("sign-in screens in %s", (lang) => {
  it("login shows only the Google button: no email or password field, no email links", () => {
    h.language = lang;
    const { container } = render(<LoginPage />);
    expect(screen.getByRole("button", { name: ta("auth.google", {}, lang) })).toBeTruthy();
    expect(screen.getAllByRole("button")).toHaveLength(1);
    expect(container.querySelectorAll("input, textarea, form")).toHaveLength(0);
    expect(container.textContent).not.toMatch(PASSWORD_WORDS);
    expect(Array.from(container.querySelectorAll("a")).map((a) => a.getAttribute("href"))).toEqual(["/terms", "/privacy"]);
  });

  it("sign-up shows the consent box and the Google button, and no email or password field", () => {
    h.language = lang;
    const { container } = render(<SignupPage />);
    expect(screen.getByRole("button", { name: ta("auth.google", {}, lang) })).toBeTruthy();
    expect(container.querySelectorAll("input:not([type=checkbox]), form")).toHaveLength(0);
    expect(screen.getAllByRole("checkbox")).toHaveLength(1);
    expect(container.textContent).not.toMatch(PASSWORD_WORDS);
  });
});

describe("the Hindi text", () => {
  it("has a Hindi Google label", () => {
    expect(ta("auth.google", {}, "hi")).toBe("Google से जारी रखें");
  });
});
