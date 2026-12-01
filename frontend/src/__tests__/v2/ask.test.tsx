// @vitest-environment jsdom
import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { FollowUp, FollowUpMessage } from "@/v2/lib/schemas";
import { AskRohini, counterLabel, counterTone } from "@/v2/screens/ask";
import { renderInApp, setup, swapApi, withOverrides } from "./harness";

vi.mock("next/navigation", async () => (await import("./nav-state")).navigationMock());
afterEach(cleanup);

describe("the counter's words and colours", () => {
  it("are calm at 20 and 19, gold at 5, red at 1 and 0", () => {
    expect([20, 19, 6].map(counterTone)).toEqual(["teal", "teal", "teal"]);
    expect([5, 2].map(counterTone)).toEqual(["gold", "gold"]);
    expect([1, 0].map(counterTone)).toEqual(["danger", "danger"]);
    expect(counterLabel(20)).toBe("20 questions left");
    expect(counterLabel(19)).toBe("19 questions left");
    expect(counterLabel(5)).toBe("5 questions left");
    expect(counterLabel(1)).toBe("1 question left");
    expect(counterLabel(0)).toBe("No questions left");
  });
});

const msg = (id: string, role: "user" | "assistant", text: string, urgent = false): FollowUpMessage => ({ id, role, text, urgent, createdAt: "2026-12-01T00:00:00Z", ref: null });

async function openWith(remaining: number, messages: FollowUpMessage[] = [], extra: Parameters<typeof withOverrides>[1] = {}) {
  const base = await setup({ path: "/ask", search: "id=c-demo-1" });
  const state: FollowUp = { remaining, limit: 20, messages };
  swapApi(withOverrides(base, { getFollowUp: vi.fn(async () => ({ ...state })), ...extra }));
  renderInApp(<AskRohini />);
}

describe("Ask Rohini: twenty questions per analysis, counted by the server", () => {
  it.each([
    [20, "20 questions left"],
    [19, "19 questions left"],
    [5, "5 questions left"],
    [1, "1 question left"],
    [0, "No questions left"],
  ])("shows %i left as “%s”, from the server's response", async (n, label) => {
    await openWith(n);
    expect((await screen.findByTestId("counter")).textContent).toBe(label);
  });

  it("warns at 5 and on the last question", async () => {
    await openWith(5);
    await screen.findByText("Only 5 questions left for this report.");
    cleanup();
    await openWith(1);
    await screen.findByText("This is your last question for this report.");
  });

  it("takes the new count from the answer, not from counting on the screen", async () => {
    const askFollowUp = vi.fn(async () => ({ added: [msg("a", "user", "q"), msg("b", "assistant", "an answer")], remaining: 7, limit: 20 }));
    await openWith(20, [], { askFollowUp });
    fireEvent.change(await screen.findByLabelText("Ask a question"), { target: { value: "What does my LDL mean?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send question" }));
    await screen.findByText("an answer");
    expect(screen.getByTestId("counter").textContent).toBe("7 questions left");
  });

  it("at zero it explains, locks the composer, and offers a new analysis", async () => {
    await openWith(0, [msg("1", "user", "q"), msg("2", "assistant", "a")]);
    await screen.findByText(/You.ve used all 20 questions/);
    expect(screen.getByText(/A new analysis comes with its own 20 questions/)).toBeTruthy();
    // an ordinary question cannot be sent, but the emergency line stays visible and the box stays open for an emergency message
    expect((screen.getByRole("button", { name: "Send question" }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByTestId("exhausted-urgent").textContent).toMatch(/call 112 or 108 now\. Do not wait for Rohini/);
    expect((screen.getByLabelText("Ask a question") as HTMLTextAreaElement).placeholder).toMatch(/112 or 108/);
    expect(screen.getByRole("button", { name: /Start a new analysis/ })).toBeTruthy();
  });

  it("shows an urgent-care answer prominently, exactly as the server sent it", async () => {
    await openWith(18, [msg("1", "user", "chest pain right now"), msg("2", "assistant", "Please call 112 or 108 now.", true)]);
    await screen.findByText("Please call 112 or 108 now.");
    expect(screen.getByText("Urgent")).toBeTruthy();
  });

  it("when a question does not go through, it re-reads the server's count instead of guessing", async () => {
    let calls = 0;
    const getFollowUp = vi.fn(async (): Promise<FollowUp> => (calls++ === 0 ? { remaining: 20, limit: 20, messages: [] } : { remaining: 19, limit: 20, messages: [msg("1", "user", "q")] }));
    const askFollowUp = vi.fn(async () => { throw new Error("offline"); });
    await openWith(20, [], { getFollowUp, askFollowUp });
    fireEvent.change(await screen.findByLabelText("Ask a question"), { target: { value: "hello" } });
    fireEvent.click(screen.getByRole("button", { name: "Send question" }));
    await screen.findByRole("alert");
    await waitFor(() => expect(screen.getByTestId("counter").textContent).toBe("19 questions left"));
  });
});
