// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("@/components/chat/chat-home", () => ({ ChatHome: () => <div data-testid="chat-home" /> }));

import { HomeScreen } from "@/components/chat/home-screen";

afterEach(cleanup);

describe("Home", () => {
  it("is the chat-style start: greeting and one box, with history left to the side pane", () => {
    render(<HomeScreen />);
    expect(screen.getByTestId("chat-home")).toBeTruthy();
    expect(screen.queryByTestId("new-review")).toBeNull();
  });
});
