// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

const state = vi.hoisted(() => ({ balance: 1 as number | undefined, opened: vi.fn() }));

vi.mock("next/navigation", () => ({ usePathname: () => "/cases/c2", useSearchParams: () => new URLSearchParams(), useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/features/role/use-role", () => ({ useRole: () => ({ mode: "patient", modes: ["patient"], setMode: vi.fn(), needsChoice: false, loading: false }) }));
vi.mock("@/features/auth/auth-context", () => ({ useAuth: () => ({ user: { email: "me@example.test" } }) }));
vi.mock("@/features/case/hooks", () => ({
  useCases: () => ({
    status: "success",
    data: [
      { id: "c1", title: "Knee pain", concern: "x", status: "complete" },
      { id: "c2", title: "Blood sugar report", concern: "y", status: "processing" },
    ],
    reload: vi.fn(),
  }),
}));
vi.mock("@/features/credits/hooks", () => ({
  useCredits: () => ({ data: state.balance === undefined ? undefined : { balance: state.balance }, status: "success" }),
  openBuyCredits: state.opened,
}));
vi.mock("@/features/family/language", () => ({ useUiLang: () => "en" }));

import { Sidebar } from "@/components/layout/sidebar";

afterEach(cleanup);

describe("the left pane", () => {
  it("has a new chat, the history with the open one marked, reports left and settings", () => {
    render(<Sidebar />);
    expect(screen.getByRole("link", { name: "New case" }).getAttribute("href")).toBe("/home");
    expect(screen.getByRole("link", { name: /Knee pain/ }).getAttribute("href")).toBe("/cases/c1");
    expect(screen.getByRole("link", { name: /Blood sugar report/ }).getAttribute("aria-current")).toBe("page");
    expect(screen.getByRole("link", { name: /Settings/ }).getAttribute("href")).toBe("/profile");
    expect(screen.getByTestId("credits-button").textContent).toContain("1 report left");
  });

  it("gives a doctor or clinic a way in, right in the menu", () => {
    render(<Sidebar />);
    expect(screen.getByTestId("for-clinics").getAttribute("href")).toBe("/clinic/apply");
  });

  it("opens the plans window from the reports button, and closes the drawer", async () => {
    const onNavigate = vi.fn();
    render(<Sidebar onNavigate={onNavigate} />);
    await userEvent.setup().click(screen.getByTestId("credits-button"));
    expect(state.opened).toHaveBeenCalled();
    expect(onNavigate).toHaveBeenCalled();
  });

  it("says plainly when there are no reports left", () => {
    state.balance = 0;
    render(<Sidebar />);
    expect(screen.getByTestId("credits-button").textContent).toContain("No reports left");
    state.balance = 1;
  });
});
