// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const state = vi.hoisted(() => ({ balance: 5 as number, cases: [] as unknown[] }));

vi.mock("@/features/auth/auth-context", () => ({ useAuth: () => ({ user: { displayName: "Asha" } }) }));
vi.mock("@/features/case/hooks", () => ({ useCases: () => ({ status: "success", data: state.cases, reload: vi.fn() }) }));
vi.mock("@/features/credits/hooks", () => ({ useCredits: () => ({ data: { balance: state.balance } }), openBuyCredits: vi.fn() }));
vi.mock("@/features/family/language", () => ({ useUiLang: () => "en" }));
vi.mock("@/components/chat/chat-home", () => ({ ChatHome: () => <div data-testid="chat-home" /> }));

import { HomeScreen } from "@/components/chat/home-screen";

afterEach(cleanup);
const c = (id: string, title: string, updatedAt: string) => ({ id, title, concern: title, status: "complete", updatedAt });

describe("Home", () => {
  it("goes straight to a new review when there are none yet", () => {
    state.cases = [];
    render(<HomeScreen />);
    expect(screen.getByTestId("chat-home")).toBeTruthy();
  });

  it("shows a big New review button and recent cases as cards, newest first", () => {
    state.cases = [c("a", "Old", "2026-01-01T00:00:00Z"), c("b", "New", "2026-02-01T00:00:00Z")];
    render(<HomeScreen />);
    expect(screen.getByTestId("new-review")).toBeTruthy();
    const links = screen.getAllByRole("link");
    expect(links.map((l) => l.textContent)).toEqual([expect.stringContaining("New"), expect.stringContaining("Old")]);
  });

  it("mentions credits only when about to run out", () => {
    state.cases = [c("a", "Old", "2026-01-01T00:00:00Z")];
    state.balance = 5;
    const { unmount } = render(<HomeScreen />);
    expect(screen.queryByTestId("low-credits")).toBeNull();
    unmount();
    state.balance = 1;
    render(<HomeScreen />);
    expect(screen.getByTestId("low-credits").textContent).toContain("1 report left");
  });
});
