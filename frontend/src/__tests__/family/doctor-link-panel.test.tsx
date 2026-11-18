// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { decodeCreatedShareLink, decodeShareLinkFeedback, decodeShareLinkSummary } from "@/lib/api/http/case-share";

const m = vi.hoisted(() => ({
  createShareLink: vi.fn(),
  listShareLinks: vi.fn(),
  listShareFeedback: vi.fn(),
  revokeShareLink: vi.fn(),
}));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});

import { DoctorLinkPanel } from "@/components/report/doctor-link-panel";

beforeEach(() => {
  Object.values(m).forEach((fn) => fn.mockReset());
  m.listShareLinks.mockResolvedValue([]);
  m.listShareFeedback.mockResolvedValue([]);
});
afterEach(cleanup);

const summary = (over: { note?: string; viewCount?: number } = {}) =>
  decodeShareLinkSummary({
    id: "link-1",
    case_id: "case-1",
    run_id: "run-1",
    created_at: "2026-05-01T00:00:00Z",
    expires_at: "2026-06-01T00:00:00Z",
    view_count: over.viewCount ?? 0,
    status: "active",
    ...(over.note !== undefined ? { note: over.note } : {}),
  });

describe("DoctorLinkPanel", () => {
  it("creates a link and shows the one-time token with copy and done", async () => {
    m.createShareLink.mockResolvedValue(decodeCreatedShareLink({ id: "link-1", token: "tok-abc-123", expires_at: "2026-06-01T00:00:00Z" }));
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText } });
    render(<DoctorLinkPanel caseId="case-1" runId="run-1" />);
    await userEvent.click(await screen.findByRole("button", { name: "Create a link" }));
    expect(m.createShareLink).toHaveBeenCalledWith("case-1", { runId: "run-1", note: undefined });
    expect(await screen.findByText("Your link is ready")).toBeTruthy();
    const url = screen.getByText(/\/shared\/tok-abc-123$/);
    expect(url).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: /Copy link/ }));
    expect(writeText).toHaveBeenCalledWith(url.textContent);
    await userEvent.click(screen.getByRole("button", { name: "Done" }));
    expect(screen.queryByText("Your link is ready")).toBeNull();
  });

  it("will not create a link when the review is not finished", async () => {
    render(<DoctorLinkPanel caseId="case-1" runId={undefined} />);
    await userEvent.click(await screen.findByRole("button", { name: "Create a link" }));
    expect(m.createShareLink).not.toHaveBeenCalled();
    expect(await screen.findByText(/not finished yet/)).toBeTruthy();
  });

  it("sends the trimmed note with the request", async () => {
    m.createShareLink.mockResolvedValue(decodeCreatedShareLink({ id: "link-1", token: "tok-abc-123", expires_at: "2026-06-01T00:00:00Z" }));
    render(<DoctorLinkPanel caseId="case-1" runId="run-1" />);
    await userEvent.type(await screen.findByPlaceholderText(/Label for yourself/), "  Dr Mehta  ");
    await userEvent.click(screen.getByRole("button", { name: "Create a link" }));
    expect(m.createShareLink).toHaveBeenCalledWith("case-1", { runId: "run-1", note: "Dr Mehta" });
  });

  it("lists existing links with their status and lets the owner revoke one", async () => {
    m.listShareLinks.mockResolvedValue([summary({ note: "Dr Mehta", viewCount: 2 })]);
    m.revokeShareLink.mockResolvedValue(undefined);
    render(<DoctorLinkPanel caseId="case-1" runId="run-1" />);
    const row = await screen.findByText("Active");
    expect(row).toBeTruthy();
    expect(screen.getByText(/Dr Mehta/)).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Switch off" }));
    expect(screen.getByText(/Switch this link off/)).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Switch off" }));
    await waitFor(() => expect(m.revokeShareLink).toHaveBeenCalledWith("case-1", "link-1"));
  });

  it("a revoke confirmation can be cancelled without revoking", async () => {
    m.listShareLinks.mockResolvedValue([summary()]);
    render(<DoctorLinkPanel caseId="case-1" runId="run-1" />);
    await userEvent.click(await screen.findByRole("button", { name: "Switch off" }));
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(m.revokeShareLink).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Switch off" })).toBeTruthy();
  });

  it("shows feedback a doctor has left", async () => {
    m.listShareFeedback.mockResolvedValue([decodeShareLinkFeedback({ link_id: "link-1", case_id: "case-1", rating: "accurate", note: "Looks right", created_at: "2026-05-02T00:00:00Z" })]);
    render(<DoctorLinkPanel caseId="case-1" runId="run-1" />);
    const section = await screen.findByText("What your doctor said");
    expect(within(section.parentElement as HTMLElement).getByText("Matches the records")).toBeTruthy();
    expect(screen.getByText("Looks right")).toBeTruthy();
  });

  it("shows nothing for links or feedback sections when there are none", async () => {
    render(<DoctorLinkPanel caseId="case-1" runId="run-1" />);
    await waitFor(() => expect(m.listShareLinks).toHaveBeenCalled());
    expect(screen.queryByText("Your links")).toBeNull();
    expect(screen.queryByText("What your doctor said")).toBeNull();
  });
});
