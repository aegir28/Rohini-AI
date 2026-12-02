// @vitest-environment jsdom
import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PatientApiError } from "@/v2/lib/api";
import { STAGE_CODES } from "@/v2/lib/constants";
import { highestStageIndex, percentFromFeed, secondsSinceLastEvent, viewOf } from "@/v2/lib/progress";
import type { ProgressFeed } from "@/v2/lib/schemas";
import { Analysis } from "@/v2/screens/analysis";
import { createMockPatientApi } from "@/v2/lib/api-mock";
import { renderInApp, setup, swapApi, withOverrides } from "./harness";
import { nav } from "./nav-state";

vi.mock("next/navigation", async () => (await import("./nav-state")).navigationMock());
afterEach(cleanup);

const feed = (upTo: number, over: Partial<ProgressFeed> = {}): ProgressFeed => ({
  caseId: "c1",
  state: "running",
  notice: null,
  percent: null,
  failureMessage: null,
  events: STAGE_CODES.slice(0, upTo + 1).map((stage, i) => ({ seq: i + 1, stage, at: new Date(Date.now() - 1000).toISOString() })),
  ...over,
});

describe("progress is derived only from the feed's events", () => {
  it("takes the stage from the furthest event and the percentage from that stage", () => {
    expect(highestStageIndex(feed(0))).toBe(0);
    expect(percentFromFeed(feed(0))).toBe(17);
    expect(percentFromFeed(feed(2))).toBe(50);
    expect(percentFromFeed(feed(4))).toBe(83);
    expect(percentFromFeed(feed(5, { state: "complete" }))).toBe(100);
    // out-of-order delivery cannot move it backwards
    const shuffled = feed(3);
    shuffled.events.reverse();
    expect(highestStageIndex(shuffled)).toBe(3);
  });

  it("prefers the server's own percentage when it sends one", () => {
    expect(percentFromFeed(feed(1, { percent: 41.6 }))).toBe(42);
  });

  it("maps the feed to a view: running, warning, stalled, failed, done", () => {
    expect(viewOf(feed(1), { pollFailures: 0 })).toBe("running");
    expect(viewOf(feed(2, { notice: "partial" }), { pollFailures: 0 })).toBe("partial-warning");
    expect(viewOf(feed(2), { pollFailures: 2 })).toBe("stalled");
    expect(viewOf(feed(2, { state: "failed" }), { pollFailures: 5 })).toBe("failed");
    expect(viewOf(feed(5, { state: "complete" }), { pollFailures: 0 })).toBe("done");
    expect(viewOf(feed(5, { state: "partial" }), { pollFailures: 0 })).toBe("done");
    expect(viewOf(null, { pollFailures: 0 })).toBe("running");
  });

  it("measures slowness from the last event, not from a timer on the screen", () => {
    const f = feed(1);
    f.events[1].at = new Date(Date.now() - 30_000).toISOString();
    expect(secondsSinceLastEvent(f, Date.now())).toBeGreaterThanOrEqual(30);
  });
});

async function show(f: ProgressFeed | (() => Promise<ProgressFeed>), extra: Parameters<typeof withOverrides>[1] = {}) {
  const base = await setup({ path: "/analysis", search: "id=c1" });
  const getProgress = vi.fn(typeof f === "function" ? f : async () => f);
  const api = withOverrides(base, { getProgress, ...extra });
  swapApi(api);
  renderInApp(<Analysis />);
  return { api, getProgress };
}

describe("the analysis screen", () => {
  it("shows the plain-language stage the feed is at, with its percentage", async () => {
    await show(feed(2));
    await screen.findByRole("heading", { name: "Reviewing the medical information" });
    expect(screen.getByRole("progressbar", { name: "Report progress" }).getAttribute("aria-valuenow")).toBe("50");
    expect(screen.getByText("Step 3 of 5")).toBeTruthy();
  });

  it("only ever names the six generic stages", async () => {
    await show(feed(3));
    const steps = await screen.findAllByRole("listitem");
    expect(steps.map((s) => s.textContent)).toEqual([
      expect.stringContaining("Your information has been received"),
      expect.stringContaining("Understanding your medical history"),
      expect.stringContaining("Reviewing the medical information"),
      expect.stringContaining("Connecting the important findings"),
      expect.stringContaining("Preparing your report"),
    ]);
  });

  it("warns, and keeps going, when one document was hard to read", async () => {
    await show(feed(2, { notice: "partial" }));
    await screen.findByText(/One document was hard to read/);
  });

  it("tells the person the case is safe when the connection drops, and Reconnect asks again", async () => {
    let n = 0;
    const { getProgress } = await show(async () => {
      n++;
      if (n <= 4) throw new PatientApiError(0, "NETWORK_ERROR", "We couldn't reach Rohini. Check your connection.");
      return feed(3);
    });
    const reconnect = await screen.findByRole("button", { name: /Reconnect/ }, { timeout: 6000 });
    await screen.findByText(/Connection lost/);
    fireEvent.click(reconnect);
    await screen.findByRole("heading", { name: "Connecting the important findings" }, { timeout: 4000 });
    expect(getProgress).toHaveBeenCalledWith(expect.any(String), "c1", expect.objectContaining({ manual: true }));
  }, 15000);

  it("shows failure, that the credit came back, and retries", async () => {
    let failed = true;
    const retryCase = vi.fn(async () => { failed = false; });
    const message = "We couldn't finish your report this time. Your information is saved and your report credit has been returned. You can try again.";
    await show(async () => (failed ? feed(2, { state: "failed", failureMessage: message }) : feed(0)), { retryCase });
    await screen.findByText("We couldn't finish this report");
    expect(screen.getByText(message)).toBeTruthy();
    expect(screen.queryByText(/Something went wrong/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Try again/ }));
    await waitFor(() => expect(retryCase).toHaveBeenCalledTimes(1));
    await screen.findByRole("heading", { name: "Your information has been received" });
  });

  it("offers the finished report when the feed says complete (also after a reload, since the feed is stored)", async () => {
    await show(feed(5, { state: "complete" }));
    const open = await screen.findByRole("button", { name: /View your report/ });
    fireEvent.click(open);
    expect(nav.push).toHaveBeenCalledWith("/report?id=c1");
  });

  it("tells a slow run that it does not need to be watched, and lets the person leave and come back", async () => {
    const slow = feed(1);
    slow.events[1].at = new Date(Date.now() - 60_000).toISOString();
    await show(slow);
    await screen.findByText(/You don.t need to wait here/, undefined, { timeout: 3000 });
    fireEvent.click(screen.getByRole("button", { name: /Keep working in the background/ }));
    expect(nav.push).toHaveBeenCalledWith("/reports");
  });

  it("does not show another profile's case", async () => {
    const base = createMockPatientApi({ fast: true });
    await show(async () => { throw new PatientApiError(404, "NOT_FOUND", "We couldn't find that."); }, { listReports: base.listReports });
    await screen.findByText(/isn.t available for the selected profile/);
  });
});
