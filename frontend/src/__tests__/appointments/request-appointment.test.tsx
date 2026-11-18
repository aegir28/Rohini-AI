// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({ lookupClinic: vi.fn(), requestAppointment: vi.fn(), listCases: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});

import { RequestAppointment, nextDays } from "@/components/appointments/request-appointment";
import { ApiError } from "@/lib/api";

const base = { code: "C", ageYears: 40, sex: "F" as const, concern: "knee pain", documentCount: 1, updatedAt: "2026-01-01T00:00:00Z" };
const DONE = { ...base, id: "case-1", status: "complete" as const, runId: "run-1", title: "Knee pain" };

beforeEach(() => {
  m.lookupClinic.mockReset().mockResolvedValue({ label: "City Clinic", kind: "clinic" });
  m.requestAppointment.mockReset().mockResolvedValue("appt-1");
  m.listCases.mockReset().mockResolvedValue([DONE]);
});
afterEach(() => cleanup());

describe("nextDays", () => {
  it("lists the next 14 local days starting today, as yyyy-mm-dd", () => {
    const days = nextDays(new Date(2026, 10, 30, 22, 0), "en");
    expect(days).toHaveLength(14);
    expect(days[0]).toEqual({ value: "2026-11-30", label: "Today" });
    expect(days[1]).toEqual({ value: "2026-12-01", label: "Tomorrow" });
    expect(days[13]!.value).toBe("2026-12-13");
  });
});

describe("RequestAppointment", () => {
  it("names the clinic and says it is a request, not a booking", async () => {
    render(<RequestAppointment code="CLINICA1" />);
    expect(await screen.findByText(/City Clinic will confirm or decline/)).toBeTruthy();
    expect(screen.getByText(/this is a request, not a booking/)).toBeTruthy();
  });

  it("sends nothing until a day, a time and consent are all given", async () => {
    render(<RequestAppointment code="CLINICA1" />);
    const send = await screen.findByRole("button", { name: "Send request" });
    expect((send as HTMLButtonElement).disabled).toBe(true);
    await userEvent.click(screen.getByLabelText("Tomorrow"));
    await userEvent.click(screen.getByLabelText("Morning (9 to 12)"));
    expect((send as HTMLButtonElement).disabled).toBe(true); // no consent yet
    await userEvent.click(screen.getByTestId("appt-consent"));
    expect((send as HTMLButtonElement).disabled).toBe(false);
  });

  it("sends the chosen day, time, typed name and attached case, then confirms", async () => {
    render(<RequestAppointment code="CLINICA1" />);
    await userEvent.click(await screen.findByLabelText("Tomorrow"));
    await userEvent.click(screen.getByLabelText("Evening (4 to 8)"));
    await userEvent.type(screen.getByLabelText(/Your name or phone ending/), "Asha K, ends 1122");
    await userEvent.selectOptions(screen.getByLabelText(/Also send one finished case/), "case-1");
    await userEvent.click(screen.getByTestId("appt-consent"));
    await userEvent.click(screen.getByRole("button", { name: "Send request" }));
    await waitFor(() => expect(m.requestAppointment).toHaveBeenCalledTimes(1));
    const arg = m.requestAppointment.mock.calls[0]![0];
    expect(arg).toMatchObject({ code: "CLINICA1", slot: "evening", label: "Asha K, ends 1122", caseId: "case-1", runId: "run-1" });
    expect(arg.date).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    expect(await screen.findByTestId("appt-sent")).toBeTruthy();
  });

  it("attaches no case when none is chosen", async () => {
    render(<RequestAppointment code="CLINICA1" />);
    await userEvent.click(await screen.findByLabelText("Tomorrow"));
    await userEvent.click(screen.getByLabelText("Morning (9 to 12)"));
    await userEvent.click(screen.getByTestId("appt-consent"));
    await userEvent.click(screen.getByRole("button", { name: "Send request" }));
    await waitFor(() => expect(m.requestAppointment).toHaveBeenCalled());
    expect(m.requestAppointment.mock.calls[0]![0].caseId).toBeUndefined();
  });

  it("says plainly when five requests are already waiting", async () => {
    m.requestAppointment.mockRejectedValueOnce(new ApiError(409, "CONFLICT", "x", "r"));
    render(<RequestAppointment code="CLINICA1" />);
    await userEvent.click(await screen.findByLabelText("Tomorrow"));
    await userEvent.click(screen.getByLabelText("Morning (9 to 12)"));
    await userEvent.click(screen.getByTestId("appt-consent"));
    await userEvent.click(screen.getByRole("button", { name: "Send request" }));
    expect((await screen.findByRole("alert")).textContent).toContain("five requests");
  });

  it("reads the same for a clinic that is closed or a code that never existed", async () => {
    m.lookupClinic.mockRejectedValue(new Error("NOT_FOUND"));
    render(<RequestAppointment code="NOSUCH" />);
    expect(await screen.findByText("This clinic is not taking appointment requests right now.")).toBeTruthy();
  });
});
