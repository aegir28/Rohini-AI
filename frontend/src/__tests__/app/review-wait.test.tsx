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

describe("the progress bar", () => {
  const bar = () => screen.getByRole("progressbar");
  const value = () => Number(bar().getAttribute("aria-valuenow"));

  it("shows the backend's progress as a standard progress bar", () => {
    render(<ReviewWait progress={0.42} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    expect(bar().getAttribute("aria-valuemin")).toBe("0");
    expect(bar().getAttribute("aria-valuemax")).toBe("100");
    expect(value()).toBe(42);
    expect(bar().getAttribute("aria-label")).toBe("Review progress");
    expect(screen.getByTestId("review-progress").getAttribute("data-percent")).toBe("42");
  });

  it("follows the backend and never moves by itself", () => {
    const { rerender } = render(<ReviewWait progress={0} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    expect(value()).toBe(0);
    act(() => {
      vi.advanceTimersByTime(60_000); // a minute passes with no news from the backend
    });
    expect(value()).toBe(0);
    rerender(<ReviewWait progress={0.5} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    expect(value()).toBe(50);
  });

  it("only moves forward while one review runs, and starts again for a new review", () => {
    const { rerender } = render(<ReviewWait progress={0.6} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    rerender(<ReviewWait progress={0.4} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    expect(value()).toBe(60); // a lower reading is not shown as the review going backwards
    rerender(<ReviewWait progress={0.1} startedAt="2026-10-28T10:05:00Z" lang="en" />);
    expect(value()).toBe(10); // a different start time is a new review
  });

  it("is safe for odd values", () => {
    const { rerender } = render(<ReviewWait progress={Number.NaN} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    expect(value()).toBe(0);
    rerender(<ReviewWait progress={7} startedAt="2026-10-28T10:01:00Z" lang="en" />);
    expect(value()).toBe(100);
    rerender(<ReviewWait progress={-3} startedAt="2026-10-28T10:02:00Z" lang="en" />);
    expect(value()).toBe(0);
  });

  it("shows no number and no words of its own, and is named in Hindi and Hinglish", () => {
    const { rerender } = render(<ReviewWait progress={0.42} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    expect(bar().textContent).toBe("");
    expect(document.body.textContent).not.toMatch(/42|%/);
    rerender(<ReviewWait progress={0.42} startedAt="2026-10-28T10:00:00Z" lang="hi" />);
    expect(bar().getAttribute("aria-label")).toBe("समीक्षा की प्रगति");
    rerender(<ReviewWait progress={0.42} startedAt="2026-10-28T10:00:00Z" lang="hinglish" />);
    expect(bar().getAttribute("aria-label")).toBe("Review ki progress");
  });

  it("is not shown on the failed screen, which says what happened instead", () => {
    render(<ReviewWait progress={0.4} failed lang="en" onRetry={() => undefined} />);
    expect(screen.queryByRole("progressbar")).toBeNull();
  });
});
