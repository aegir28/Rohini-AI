// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({
  getMyAppointments: vi.fn(),
  cancelAppointment: vi.fn(),
  getClinicAppointments: vi.fn(),
  decideClinicAppointment: vi.fn(),
}));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});
vi.mock("next/link", () => ({ default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a> }));

import { ClinicAppointments } from "@/components/appointments/clinic-appointments";
import { MyAppointments } from "@/components/appointments/my-appointments";

const mine = (over: object) => ({ id: "a1", clinicLabel: "City Clinic", date: "2026-11-21", slot: "morning", status: "requested", createdAt: "2026-11-18T10:00:00Z", ...over });
const theirs = (over: object) => ({ id: "r1", date: "2026-11-21", slot: "evening", isNewPatient: true, status: "requested", createdAt: "2026-11-18T10:00:00Z", ...over });

beforeEach(() => {
  for (const f of Object.values(m)) f.mockReset();
  m.cancelAppointment.mockResolvedValue(undefined);
  m.decideClinicAppointment.mockResolvedValue(undefined);
});
afterEach(() => cleanup());

describe("MyAppointments", () => {
  it("shows each request with its status, and the clinic's note and a call button once confirmed", async () => {
    m.getMyAppointments.mockResolvedValue([
      mine({ id: "a1", status: "confirmed", reply: "Come at 10:30", clinicPhone: "+91 83054 20837" }),
      mine({ id: "a2", status: "declined" }),
    ]);
    render(<MyAppointments />);
    const rows = await screen.findAllByTestId("my-appointment");
    expect(within(rows[0]!).getByText("Confirmed")).toBeTruthy();
    expect(within(rows[0]!).getByText("Come at 10:30")).toBeTruthy();
    expect(within(rows[0]!).getByRole("link", { name: /Call the clinic/ }).getAttribute("href")).toBe("tel:+918305420837");
    expect(within(rows[1]!).getByText("Declined")).toBeTruthy();
    expect(within(rows[1]!).queryByRole("link", { name: /Call/ })).toBeNull(); // only a confirmed one can be called from here
  });

  it("can cancel a waiting request, but not a declined one", async () => {
    m.getMyAppointments.mockResolvedValue([mine({ id: "a1" }), mine({ id: "a2", status: "declined" })]);
    render(<MyAppointments />);
    const rows = await screen.findAllByTestId("my-appointment");
    expect(within(rows[1]!).queryByRole("button", { name: "Cancel request" })).toBeNull();
    await userEvent.click(within(rows[0]!).getByRole("button", { name: "Cancel request" }));
    await waitFor(() => expect(m.cancelAppointment).toHaveBeenCalledWith("a1"));
  });

  it("points an empty list at Nearby", async () => {
    m.getMyAppointments.mockResolvedValue([]);
    render(<MyAppointments />);
    expect(await screen.findByText(/No requests yet/)).toBeTruthy();
  });
});

describe("ClinicAppointments", () => {
  it("shows the label the patient typed and whether they are new, never anything else about them", async () => {
    m.getClinicAppointments.mockResolvedValue([
      theirs({ id: "r1", patientLabel: "Asha K, ends 1122", isNewPatient: true }),
      theirs({ id: "r2", isNewPatient: false, status: "confirmed", reply: "10:30" }),
    ]);
    render(<ClinicAppointments partnerId="p1" />);
    const rows = await screen.findAllByTestId("clinic-appointment");
    expect(within(rows[0]!).getByTestId("clinic-appointment-label").textContent).toBe("Asha K, ends 1122");
    expect(within(rows[0]!).getByTestId("clinic-appointment-new").textContent).toBe("New patient");
    expect(within(rows[1]!).getByTestId("clinic-appointment-label").textContent).toBe("A patient");
    expect(within(rows[1]!).getByTestId("clinic-appointment-new").textContent).toBe("Seen before");
  });

  it("confirms with a short note", async () => {
    m.getClinicAppointments.mockResolvedValue([theirs({ id: "r1" })]);
    render(<ClinicAppointments partnerId="p1" />);
    const row = await screen.findByTestId("clinic-appointment");
    await userEvent.type(within(row).getByLabelText(/Note for the patient/), "Come at 10:30");
    await userEvent.click(within(row).getByRole("button", { name: "Confirm" }));
    await waitFor(() => expect(m.decideClinicAppointment).toHaveBeenCalledWith("p1", "r1", "confirmed", "Come at 10:30"));
  });

  it("declines without a note and says so if it was already answered", async () => {
    m.getClinicAppointments.mockResolvedValue([theirs({ id: "r1" })]);
    m.decideClinicAppointment.mockRejectedValueOnce(new Error("NOT_FOUND"));
    render(<ClinicAppointments partnerId="p1" />);
    await userEvent.click(await screen.findByRole("button", { name: "Decline" }));
    await waitFor(() => expect(m.decideClinicAppointment).toHaveBeenCalledWith("p1", "r1", "declined", undefined));
    expect((await screen.findByRole("alert")).textContent).toContain("already be answered");
  });

  it("offers answers only for a waiting request, and opens the case they attached", async () => {
    m.getClinicAppointments.mockResolvedValue([theirs({ id: "r1", status: "confirmed", linkId: "l1" })]);
    render(<ClinicAppointments partnerId="p1" />);
    const row = await screen.findByTestId("clinic-appointment");
    expect(within(row).queryByRole("button", { name: "Confirm" })).toBeNull();
    expect(within(row).getByRole("link", { name: /Open the case they sent/ }).getAttribute("href")).toBe("/clinic/p1/l1");
  });
});
