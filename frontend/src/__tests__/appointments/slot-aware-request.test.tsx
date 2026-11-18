// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({ lookupClinic: vi.fn(), requestAppointment: vi.fn(), listCases: vi.fn(), getClinicOpenSlots: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});

import { RequestAppointment, nextDays } from "@/components/appointments/request-appointment";
import { requestHref } from "@/components/nearby/nearby-care";
import { ApiError } from "@/lib/api";

const base = { code: "C", ageYears: 40, sex: "F" as const, concern: "knee pain", documentCount: 1, updatedAt: "2026-01-01T00:00:00Z" };
const DONE = { ...base, id: "case-1", status: "complete" as const, runId: "run-1", title: "Knee pain" };
const OTHER = { ...base, id: "case-2", status: "complete" as const, runId: "run-2", title: "Cough" };

const days = nextDays(new Date(), "en");
const open = (i: number, morning: boolean, afternoon: boolean, evening: boolean) => ({ date: days[i]!.value, morning, afternoon, evening });

beforeEach(() => {
  m.lookupClinic.mockReset().mockResolvedValue({ label: "City Clinic", kind: "clinic" });
  m.requestAppointment.mockReset().mockResolvedValue("appt-1");
  m.listCases.mockReset().mockResolvedValue([DONE, OTHER]);
  // today is fully closed, tomorrow only the evening, the day after only morning and afternoon, the rest of the days closed
  m.getClinicOpenSlots.mockReset().mockResolvedValue(
    days.map((_, i) => (i === 1 ? open(i, false, false, true) : i === 2 ? open(i, true, true, false) : open(i, false, false, false))),
  );
});
afterEach(() => cleanup());

describe("only the times that are open", () => {
  it("lists only days that have an open part", async () => {
    render(<RequestAppointment code="CLINICA1" />);
    expect(await screen.findByLabelText("Tomorrow")).toBeTruthy();
    expect(screen.getByLabelText(days[2]!.label)).toBeTruthy();
    expect(screen.queryByLabelText("Today")).toBeNull();
    expect(screen.queryByLabelText(days[3]!.label)).toBeNull();
    expect(m.getClinicOpenSlots).toHaveBeenCalledWith("CLINICA1");
  });

  it("disables the closed parts of the chosen day and names them closed", async () => {
    render(<RequestAppointment code="CLINICA1" />);
    await userEvent.click(await screen.findByLabelText("Tomorrow"));
    expect((screen.getByLabelText("Evening (4 to 8)") as HTMLInputElement).disabled).toBe(false);
    expect((screen.getByLabelText(/Morning \(9 to 12\)/) as HTMLInputElement).disabled).toBe(true);
    expect((screen.getByLabelText(/Afternoon \(12 to 4\)/) as HTMLInputElement).disabled).toBe(true);
    expect(screen.getAllByText(/· Closed/)).toHaveLength(2);
  });

  it("clears a chosen part when another day closes it", async () => {
    render(<RequestAppointment code="CLINICA1" />);
    await userEvent.click(await screen.findByLabelText(days[2]!.label));
    await userEvent.click(screen.getByLabelText("Morning (9 to 12)"));
    await userEvent.click(screen.getByLabelText("Tomorrow")); // morning is closed there
    expect((screen.getByLabelText(/Morning/) as HTMLInputElement).checked).toBe(false);
    await userEvent.click(screen.getByTestId("appt-consent"));
    expect((screen.getByRole("button", { name: "Send request" }) as HTMLButtonElement).disabled).toBe(true); // no part chosen
  });

  it("says plainly when nothing is open and offers the clinic phone from Nearby", async () => {
    m.getClinicOpenSlots.mockResolvedValue(days.map((_, i) => open(i, false, false, false)));
    render(<RequestAppointment code="CLINICA1" phone="+918305420837" />);
    expect(await screen.findByText("This clinic has no free times in the next two weeks. Call them.")).toBeTruthy();
    expect(screen.getByRole("link", { name: /Call the clinic/ }).getAttribute("href")).toBe("tel:+918305420837");
    expect(screen.queryByRole("button", { name: "Send request" })).toBeNull();
  });

  it("has no call button when Nearby gave no phone", async () => {
    m.getClinicOpenSlots.mockResolvedValue(days.map((_, i) => open(i, false, false, false)));
    render(<RequestAppointment code="CLINICA1" />);
    await screen.findByTestId("appt-none-open");
    expect(screen.queryByRole("link")).toBeNull();
  });

  it("falls back to every day when the list cannot be loaded (the server still refuses a closed part)", async () => {
    m.getClinicOpenSlots.mockRejectedValue(new Error("offline"));
    render(<RequestAppointment code="CLINICA1" />);
    expect(await screen.findByLabelText("Today")).toBeTruthy();
    expect((screen.getByLabelText("Morning (9 to 12)") as HTMLInputElement).disabled).toBe(false);
  });

  it("handles the time being taken meanwhile: a plain message, the part cleared, the list reloaded", async () => {
    m.requestAppointment.mockRejectedValue(new ApiError(409, "CONFLICT", "That time was just taken. Pick another.", "req"));
    render(<RequestAppointment code="CLINICA1" />);
    await userEvent.click(await screen.findByLabelText("Tomorrow"));
    await userEvent.click(screen.getByLabelText("Evening (4 to 8)"));
    await userEvent.click(screen.getByTestId("appt-consent"));
    await userEvent.click(screen.getByRole("button", { name: "Send request" }));
    expect((await screen.findByRole("alert")).textContent).toBe("That time was just taken. Pick another.");
    expect((screen.getByLabelText("Evening (4 to 8)") as HTMLInputElement).checked).toBe(false);
    await waitFor(() => expect(m.getClinicOpenSlots.mock.calls.length).toBeGreaterThan(1));
  });

  it("still says too many waiting requests for the other 409", async () => {
    m.requestAppointment.mockRejectedValue(new ApiError(409, "CONFLICT", "You already have five requests waiting for an answer.", "req"));
    render(<RequestAppointment code="CLINICA1" />);
    await userEvent.click(await screen.findByLabelText("Tomorrow"));
    await userEvent.click(screen.getByLabelText("Evening (4 to 8)"));
    await userEvent.click(screen.getByTestId("appt-consent"));
    await userEvent.click(screen.getByRole("button", { name: "Send request" }));
    expect((await screen.findByRole("alert")).textContent).toMatch(/five requests/);
  });
});

describe("a case handed over from the result screen", () => {
  it("preselects that case but still needs consent, and sends it", async () => {
    render(<RequestAppointment code="CLINICA1" initialCaseId="case-2" />);
    await userEvent.click(await screen.findByLabelText("Tomorrow"));
    await userEvent.click(screen.getByLabelText("Evening (4 to 8)"));
    await waitFor(() => expect((screen.getByLabelText(/Also send one finished case/) as HTMLSelectElement).value).toBe("case-2"));
    const send = screen.getByRole("button", { name: "Send request" }) as HTMLButtonElement;
    expect(send.disabled).toBe(true); // consent is still required
    expect(m.requestAppointment).not.toHaveBeenCalled();
    await userEvent.click(screen.getByTestId("appt-consent"));
    await userEvent.click(send);
    await waitFor(() => expect(m.requestAppointment).toHaveBeenCalledTimes(1));
    expect(m.requestAppointment.mock.calls[0]![0]).toMatchObject({ caseId: "case-2", runId: "run-2" });
  });

  it("sends no case when the preselected one is not one of the finished cases", async () => {
    render(<RequestAppointment code="CLINICA1" initialCaseId="gone" />);
    await userEvent.click(await screen.findByLabelText("Tomorrow"));
    await userEvent.click(screen.getByLabelText("Evening (4 to 8)"));
    await userEvent.click(screen.getByTestId("appt-consent"));
    await userEvent.click(screen.getByRole("button", { name: "Send request" }));
    await waitFor(() => expect(m.requestAppointment).toHaveBeenCalledTimes(1));
    expect(m.requestAppointment.mock.calls[0]![0].caseId).toBeUndefined();
  });
});

describe("requestHref (Nearby to the request form)", () => {
  it("carries the code and the digits of the phone", () => {
    expect(requestHref({ code: "ABC1", phone: "+91 83054 20837" })).toBe("/appointment/?code=ABC1&phone=%2B918305420837");
  });
  it("carries the case and its run when one was chosen, and no phone when there is none", () => {
    expect(requestHref({ code: "ABC1" }, { caseId: "c1", runId: "r1" })).toBe("/appointment/?code=ABC1&case=c1&run=r1");
  });
});
