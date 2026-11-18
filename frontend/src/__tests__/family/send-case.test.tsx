// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({
  lookupClinic: vi.fn(),
  sendCaseToClinic: vi.fn(),
  listCases: vi.fn(),
}));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});

import { SendCase } from "@/components/clinic/send-case";

const base = { code: "C", ageYears: 40, sex: "F" as const, concern: "knee pain", documentCount: 1, updatedAt: "2026-01-01T00:00:00Z" };
const DONE = { ...base, id: "case-1", status: "complete" as const, runId: "run-1", title: "Knee pain" };
const RUNNING = { ...base, id: "case-2", status: "processing" as const, runId: "run-2", title: "Back pain" };
const DRAFT = { ...base, id: "case-3", status: "draft" as const, title: "Headache" };

beforeEach(() => {
  m.lookupClinic.mockReset().mockResolvedValue({ label: "City Clinic", kind: "clinic" });
  m.sendCaseToClinic.mockReset().mockResolvedValue(undefined);
  m.listCases.mockReset().mockResolvedValue([DONE, RUNNING, DRAFT]);
});
afterEach(() => cleanup());

describe("SendCase", () => {
  it("names the clinic and offers only finished cases", async () => {
    render(<SendCase code="CLINICA1" />);
    expect(await screen.findByText(/doctors at City Clinic will see the same report/)).toBeTruthy();
    expect(await screen.findByText("Knee pain")).toBeTruthy();
    expect(screen.queryByText("Back pain")).toBeNull();
    expect(screen.queryByText("Headache")).toBeNull();
    expect(screen.getByText("Only the people at City Clinic can open it.")).toBeTruthy();
  });

  it("sends nothing until a case is chosen AND the person has agreed, then sends that case and its run", async () => {
    render(<SendCase code="CLINICA1" />);
    const send = await screen.findByRole("button", { name: "Send to clinic" });
    expect((send as HTMLButtonElement).disabled).toBe(true);
    await userEvent.click(await screen.findByText("Knee pain"));
    expect((send as HTMLButtonElement).disabled).toBe(true); // chosen, but not yet agreed
    await userEvent.click(screen.getByTestId("send-consent"));
    expect((send as HTMLButtonElement).disabled).toBe(false);
    await userEvent.click(send);
    await waitFor(() => expect(m.sendCaseToClinic).toHaveBeenCalledWith("CLINICA1", "case-1", "run-1", undefined));
    expect(await screen.findByText("Sent. City Clinic will see it before your visit.")).toBeTruthy();
  });

  it("passes along the name the person typed, so the desk can find the case", async () => {
    render(<SendCase code="CLINICA1" />);
    await userEvent.click(await screen.findByText("Knee pain"));
    await userEvent.type(screen.getByLabelText(/Your name or phone ending/), "Asha K, ends 1122");
    await userEvent.click(screen.getByTestId("send-consent"));
    await userEvent.click(screen.getByRole("button", { name: "Send to clinic" }));
    await waitFor(() => expect(m.sendCaseToClinic).toHaveBeenCalledWith("CLINICA1", "case-1", "run-1", "Asha K, ends 1122"));
  });

  it("shows a calm error if sending fails, and lets the person try again", async () => {
    m.sendCaseToClinic.mockRejectedValueOnce(new Error("boom"));
    render(<SendCase code="CLINICA1" />);
    await userEvent.click(await screen.findByText("Knee pain"));
    await userEvent.click(screen.getByTestId("send-consent"));
    await userEvent.click(screen.getByRole("button", { name: "Send to clinic" }));
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Send to clinic" }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("reads the same for a clinic that is closed as for a code that never existed", async () => {
    m.lookupClinic.mockRejectedValue(new Error("NOT_FOUND"));
    render(<SendCase code="NOSUCH1" />);
    expect(await screen.findByText("This clinic is not taking cases right now.")).toBeTruthy();
    expect(m.listCases).not.toHaveBeenCalledWith(expect.anything());
  });

  it("points a patient with no finished case to start one", async () => {
    m.listCases.mockResolvedValue([DRAFT]);
    render(<SendCase code="CLINICA1" />);
    expect(await screen.findByText(/do not have a finished case yet/)).toBeTruthy();
    expect(screen.getAllByRole("link", { name: "Start a case" }).length).toBeGreaterThan(0);
  });
});
