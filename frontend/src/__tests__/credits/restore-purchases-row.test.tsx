// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({ restore: vi.fn() }));
vi.mock("@/features/credits/google-play-provider", () => ({ restorePlayPurchases: m.restore }));

import { RestorePurchasesRow } from "@/components/credits/restore-purchases-row";

afterEach(() => {
  cleanup();
  m.restore.mockReset();
});

describe("Restore purchases", () => {
  it("says how many reports came back", async () => {
    m.restore.mockResolvedValue(3);
    render(<RestorePurchasesRow lang="en" />);
    await userEvent.click(screen.getByRole("button", { name: /Restore purchases/ }));
    expect(await screen.findByText("3 reports added")).toBeTruthy();
  });
  it("says calmly when there is nothing, and when Hindi is chosen", async () => {
    m.restore.mockResolvedValue(0);
    render(<RestorePurchasesRow lang="hi" />);
    await userEvent.click(screen.getByRole("button", { name: /खरीदारी वापस पाएँ/ }));
    expect(await screen.findByText("वापस पाने के लिए कुछ नहीं")).toBeTruthy();
  });
  it("never shows an error when Google Play cannot be reached", async () => {
    m.restore.mockRejectedValue(new Error("boom"));
    render(<RestorePurchasesRow lang="en" />);
    await userEvent.click(screen.getByRole("button", { name: /Restore purchases/ }));
    expect(await screen.findByText("Nothing to restore")).toBeTruthy();
  });
});
