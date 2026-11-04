// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Constellation, ReviewWait } from "@/components/app/constellation";
import { STAR_COUNT } from "@/lib/app/ui-logic";

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-10-28T10:00:00Z"));
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

const lit = () => Number(screen.getByTestId("constellation").getAttribute("data-lit"));

describe("the constellation", () => {
  it("lights stars for the backend's progress", () => {
    const { rerender } = render(<ReviewWait progress={0} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    expect(lit()).toBe(0);
    rerender(<ReviewWait progress={0.5} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    expect(lit()).toBe(Math.floor(0.5 * STAR_COUNT));
    // Never complete while still running: the last star is the report.
    rerender(<ReviewWait progress={1} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    expect(lit()).toBe(STAR_COUNT - 1);
  });

  it("completes the shape when the report is ready", () => {
    render(<Constellation lit={STAR_COUNT} state="complete" lang="en" />);
    expect(screen.getByTestId("constellation").getAttribute("data-state")).toBe("complete");
    expect(document.querySelectorAll('[data-star="lit"]').length).toBe(STAR_COUNT);
  });
});

describe("the wait screen", () => {
  it("says one calm thing, the time, and a tip — and nothing about how the review works", () => {
    render(<ReviewWait progress={0.3} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    expect(screen.getByText("Your summary is taking shape")).toBeTruthy();
    expect(screen.getByText("About 3 to 4 minutes · You can close this page")).toBeTruthy();
    const text = document.body.textContent ?? "";
    for (const word of ["Reading", "Checking", "Specialist", "specialist", "agent", "%", "step", "model"]) expect(text).not.toContain(word);
  });

  it("changes the tip every 15 seconds", () => {
    render(<ReviewWait progress={0.3} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    const first = screen.getByTestId("wait-tip").textContent;
    act(() => {
      vi.advanceTimersByTime(14_000);
    });
    expect(screen.getByTestId("wait-tip").textContent).toBe(first);
    act(() => {
      vi.advanceTimersByTime(2_000);
    });
    expect(screen.getByTestId("wait-tip").textContent).not.toBe(first);
  });

  it("says it is still working when it takes a while", () => {
    render(<ReviewWait progress={0.3} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    expect(screen.queryByText("Taking a little longer. Still working.")).toBeNull();
    act(() => {
      vi.advanceTimersByTime(5 * 60 * 1000);
    });
    expect(screen.getByText("Taking a little longer. Still working.")).toBeTruthy();
    expect(screen.getByTestId("constellation").getAttribute("data-state")).toBe("slow");
  });

  it("tells the person the credit is back when it fails, and offers Try again", () => {
    const retry = vi.fn();
    render(<ReviewWait progress={0.4} failed lang="en" onRetry={retry} />);
    expect(screen.getByRole("alert").textContent).toContain("We couldn't finish this review. Your report is back.");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(retry).toHaveBeenCalledTimes(1);
    expect(document.body.textContent).not.toMatch(/error|exception|\b5\d\d\b/i);
  });

  it("speaks Hindi and Hinglish", () => {
    const { rerender } = render(<ReviewWait progress={0.3} startedAt="2026-10-28T10:00:00Z" lang="hi" />);
    expect(screen.getByText("आपका सार तैयार हो रहा है")).toBeTruthy();
    rerender(<ReviewWait progress={0.3} startedAt="2026-10-28T10:00:00Z" lang="hinglish" />);
    expect(screen.getByText("Aapka saar taiyaar ho raha hai")).toBeTruthy();
  });
});
