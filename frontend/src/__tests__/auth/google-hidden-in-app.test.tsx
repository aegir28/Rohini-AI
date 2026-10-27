// @vitest-environment jsdom
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn() }) }));
vi.mock("@/features/auth/auth-context", () => ({ useAuth: () => ({ signIn: vi.fn(), signInWithGoogle: vi.fn(), mode: "supabase" }) }));

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.resetModules();
});

describe("Google sign-in in the phone app", () => {
  it("is not shown in the app build", async () => {
    vi.stubEnv("NEXT_PUBLIC_TARGET", "app");
    vi.resetModules();
    const { GoogleSignInButton } = await import("@/features/auth/google-sign-in");
    const { container } = render(<GoogleSignInButton />);
    expect(container.textContent).not.toMatch(/google/i);
  });

  it("is still shown in the website build", async () => {
    vi.stubEnv("NEXT_PUBLIC_TARGET", "");
    vi.resetModules();
    const { GoogleSignInButton } = await import("@/features/auth/google-sign-in");
    const { container } = render(<GoogleSignInButton />);
    expect(container.textContent).toMatch(/Continue with Google/);
  });
});
