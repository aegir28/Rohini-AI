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

describe("the constellation", () => {
  it("lights stars for the backend's progress", () => {
    render(<Constellation lit={3} state="forming" lang="en" />);
    expect(Number(screen.getByTestId("constellation").getAttribute("data-lit"))).toBe(3);
  });

  it("completes the shape when the report is ready", () => {
    render(<Constellation lit={STAR_COUNT} state="complete" lang="en" />);
    expect(screen.getByTestId("constellation").getAttribute("data-state")).toBe("complete");
    expect(document.querySelectorAll('[data-star="lit"]').length).toBe(STAR_COUNT);
  });
});

describe("the wait screen", () => {
  it("shows the real percentage, the stage and the time, and nothing about how the review works", () => {
    render(<ReviewWait progress={0.3} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    expect(screen.getByText("30")).toBeTruthy();
    expect(screen.getByText("Pulling out the facts…")).toBeTruthy();
    expect(screen.getByText("About 3 to 4 minutes · You can close this page")).toBeTruthy();
    const text = document.body.textContent ?? "";
    for (const word of ["Specialist", "specialist", "agent", "model"]) expect(text).not.toContain(word);
  });

  it("names the stage from the quarter the progress is in", () => {
    const names = ["Reading documents…", "Pulling out the facts…", "Checking against evidence…", "Writing your summary…"];
    for (const [p, i] of [[0, 0], [0.24, 0], [0.25, 1], [0.5, 2], [0.75, 3], [1, 3]] as const) {
      const { unmount } = render(<ReviewWait progress={p} startedAt={`2026-10-28T10:00:0${i}Z`} lang="en" />);
      expect(screen.getByText(names[i])).toBeTruthy();
      unmount();
    }
  });

  it("fills the four segments from the same progress", () => {
    render(<ReviewWait progress={0.62} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    const fills = Array.from(document.querySelectorAll<HTMLElement>('[data-testid="review-progress"] .grid-cols-4 > div > div')).map((e) => e.style.width);
    expect(fills).toEqual(["100%", "100%", "48%", "0%"]);
  });

  it("says it is still working when it takes a while", () => {
    render(<ReviewWait progress={0.3} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    expect(screen.queryByText("Taking a little longer. Still working.")).toBeNull();
    act(() => {
      vi.advanceTimersByTime(5 * 60 * 1000);
    });
    expect(screen.getByText("Taking a little longer. Still working.")).toBeTruthy();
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
    expect(screen.getByText("तथ्य निकाल रहे हैं…")).toBeTruthy();
    rerender(<ReviewWait progress={0.3} startedAt="2026-10-28T10:00:00Z" lang="hinglish" />);
    expect(screen.getByText("Tathya nikaal rahe hain…")).toBeTruthy();
  });
});

describe("the progress ring", () => {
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

  it("shows the number inside the ring, and is named in Hindi and Hinglish", () => {
    const { rerender } = render(<ReviewWait progress={0.42} startedAt="2026-10-28T10:00:00Z" lang="en" />);
    expect(bar().textContent).toContain("42%");
    expect(bar().getAttribute("aria-valuetext")).toBe("42%, Pulling out the facts");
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
