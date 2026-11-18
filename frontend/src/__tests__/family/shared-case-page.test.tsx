// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api";

const m = vi.hoisted(() => ({
  openSharedCase: vi.fn(),
  submitSharedCaseFeedback: vi.fn(),
}));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});
vi.mock("next/navigation", () => ({ useParams: () => ({ token: "tok-abc-123" }) }));
vi.mock("@/components/dashboard/dashboard", () => ({
  Dashboard: ({ caseId, viewerName }: { caseId: string; viewerName: string }) => (
    <div data-testid="dashboard">{caseId} / {viewerName}</div>
  ),
}));

import SharedCasePage from "@/app/shared/[token]/page";

beforeEach(() => {
  m.openSharedCase.mockReset();
  m.submitSharedCaseFeedback.mockReset();
});
afterEach(cleanup);

describe("SharedCasePage", () => {
  it("shows a loading state, then the report, once it resolves", async () => {
    let resolve!: (v: unknown) => void;
    m.openSharedCase.mockReturnValue(new Promise((r) => (resolve = r)));
    render(<SharedCasePage />);
    expect(screen.getByRole("status")).toBeTruthy();
    resolve({ caseReport: { blocked: false } });
    expect(await screen.findByTestId("dashboard")).toBeTruthy();
    expect(m.openSharedCase).toHaveBeenCalledWith("tok-abc-123");
  });

  it("shows an unavailable message when the link cannot be opened", async () => {
    m.openSharedCase.mockRejectedValue(new ApiError(404, "NOT_FOUND", "not found", "req-1"));
    render(<SharedCasePage />);
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.getByText("This link is no longer available")).toBeTruthy();
  });

  it("lets the doctor send a rating and shows a thank-you", async () => {
    m.openSharedCase.mockResolvedValue({ caseReport: { blocked: false } });
    m.submitSharedCaseFeedback.mockResolvedValue(undefined);
    render(<SharedCasePage />);
    await screen.findByTestId("dashboard");
    await userEvent.type(screen.getByPlaceholderText(/A note to go with/), "All good");
    await userEvent.click(screen.getByRole("button", { name: "Matches the records" }));
    await waitFor(() =>
      expect(m.submitSharedCaseFeedback).toHaveBeenCalledWith("tok-abc-123", { rating: "accurate", note: "All good" }),
    );
    expect(await screen.findByText(/Thank you/)).toBeTruthy();
  });

  it("shows an error and lets the doctor retry when feedback fails", async () => {
    m.openSharedCase.mockResolvedValue({ caseReport: { blocked: false } });
    m.submitSharedCaseFeedback.mockRejectedValueOnce(new Error("boom"));
    render(<SharedCasePage />);
    await screen.findByTestId("dashboard");
    await userEvent.click(screen.getByRole("button", { name: "Not useful" }));
    expect(await screen.findByText("We could not send that. Please try again.")).toBeTruthy();
    expect(screen.queryByText(/Thank you/)).toBeNull();
  });

  it("reports the link as unavailable when feedback submission 404s", async () => {
    m.openSharedCase.mockResolvedValue({ caseReport: { blocked: false } });
    m.submitSharedCaseFeedback.mockRejectedValueOnce(new ApiError(404, "NOT_FOUND", "not found", "req-1"));
    render(<SharedCasePage />);
    await screen.findByTestId("dashboard");
    await userEvent.click(screen.getByRole("button", { name: "Something needs correcting" }));
    expect(await screen.findByText("This link is no longer available.")).toBeTruthy();
  });
});
