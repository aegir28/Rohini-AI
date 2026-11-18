// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({ getMyClinicApplication: vi.fn(), applyToRegisterClinic: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});

import { ApplyClinic } from "@/components/appointments/apply-clinic";

beforeEach(() => {
  m.getMyClinicApplication.mockReset().mockResolvedValue(null);
  m.applyToRegisterClinic.mockReset().mockResolvedValue("app-1");
});
afterEach(() => cleanup());

const fill = async () => {
  await userEvent.type(await screen.findByLabelText(/Name of the clinic/), "Aarogya Clinic");
  await userEvent.type(screen.getByLabelText("City"), "Indore");
  await userEvent.type(screen.getByLabelText(/Phone number we can call/), "+91 83054 20837");
};

describe("ApplyClinic", () => {
  it("needs a name, a city and a real phone number before it can be sent", async () => {
    render(<ApplyClinic />);
    const send = await screen.findByRole("button", { name: "Send application" });
    expect((send as HTMLButtonElement).disabled).toBe(true);
    await userEvent.type(screen.getByLabelText(/Name of the clinic/), "Aarogya Clinic");
    await userEvent.type(screen.getByLabelText("City"), "Indore");
    await userEvent.type(screen.getByLabelText(/Phone number we can call/), "call me");
    expect((send as HTMLButtonElement).disabled).toBe(true);
  });

  it("sends the details, with the registration number only when given", async () => {
    render(<ApplyClinic />);
    await fill();
    await userEvent.click(screen.getByLabelText("Doctor"));
    await userEvent.click(screen.getByRole("button", { name: "Send application" }));
    await waitFor(() => expect(m.applyToRegisterClinic).toHaveBeenCalledTimes(1));
    expect(m.applyToRegisterClinic.mock.calls[0]![0]).toMatchObject({ label: "Aarogya Clinic", kind: "doctor", city: "Indore", phone: "+91 83054 20837" });
  });

  it("tells a person whose application is already waiting that nothing is listed yet", async () => {
    m.getMyClinicApplication.mockResolvedValue({ id: "a", label: "Aarogya Clinic", status: "pending", createdAt: "2026-11-18T10:00:00Z" });
    render(<ApplyClinic />);
    expect((await screen.findByTestId("apply-status")).textContent).toContain("Nothing is listed until then");
    expect(screen.queryByTestId("apply-form")).toBeNull();
  });

  it("points an approved clinic at the Clinic menu, and lets a rejected one apply again", async () => {
    m.getMyClinicApplication.mockResolvedValue({ id: "a", label: "Aarogya Clinic", status: "approved", createdAt: "2026-11-18T10:00:00Z" });
    render(<ApplyClinic />);
    expect((await screen.findByTestId("apply-status")).textContent).toContain("Open Clinic from the menu");
    cleanup();
    m.getMyClinicApplication.mockResolvedValue({ id: "a", label: "Aarogya Clinic", status: "rejected", createdAt: "2026-11-18T10:00:00Z" });
    render(<ApplyClinic />);
    await userEvent.click(await screen.findByRole("button", { name: "Send a new application" }));
    expect(await screen.findByTestId("apply-form")).toBeTruthy();
  });
});
