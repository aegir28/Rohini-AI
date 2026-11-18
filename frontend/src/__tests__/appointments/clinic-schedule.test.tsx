// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({ getClinicSchedule: vi.fn(), setClinicSchedule: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});

import { ClinicScheduleCard, openState, scheduleRows } from "@/components/clinic/clinic-schedule";

beforeEach(() => {
  m.getClinicSchedule.mockReset().mockResolvedValue({ rows: [], custom: false });
  m.setClinicSchedule.mockReset().mockResolvedValue(undefined);
});
afterEach(() => cleanup());

describe("openState and scheduleRows", () => {
  it("treats a clinic that set nothing as open everywhere with the default number", () => {
    const { open, capacity } = openState({ rows: [], custom: false });
    expect(Object.values(open)).toHaveLength(21);
    expect(Object.values(open).every(Boolean)).toBe(true);
    expect(capacity).toBe(10);
  });

  it("opens only the parts with a capacity above zero once a schedule is saved", () => {
    const { open, capacity } = openState({ custom: true, rows: [{ weekday: 0, slot: "morning", capacity: 6 }, { weekday: 1, slot: "evening", capacity: 0 }] });
    expect(open["0:morning"]).toBe(true);
    expect(open["1:evening"]).toBe(false);
    expect(open["2:morning"]).toBe(false); // no row: closed
    expect(capacity).toBe(6);
  });

  it("sends all 21 parts, capacity when open and 0 when closed", () => {
    const rows = scheduleRows({ "0:morning": true }, 8);
    expect(rows).toHaveLength(21);
    expect(rows.find((r) => r.weekday === 0 && r.slot === "morning")!.capacity).toBe(8);
    expect(rows.filter((r) => r.capacity === 0)).toHaveLength(20);
  });
});

describe("ClinicScheduleCard", () => {
  it("shows 7 days by 3 parts as switches, all open, and says the clinic is open every day", async () => {
    render(<ClinicScheduleCard partnerId="p1" />);
    expect(await screen.findAllByRole("switch")).toHaveLength(21);
    expect(screen.getAllByRole("switch").every((s) => s.getAttribute("aria-checked") === "true")).toBe(true);
    expect(screen.getByText("Right now you are open every day.")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Open every day" }) as HTMLButtonElement).disabled).toBe(true); // nothing to reset
  });

  it("saves the toggles and the number", async () => {
    render(<ClinicScheduleCard partnerId="p1" />);
    await userEvent.click(await screen.findByTestId("hours-6-morning"));
    await userEvent.click(screen.getByTestId("hours-6-afternoon"));
    await userEvent.clear(screen.getByLabelText("Requests per part of the day"));
    await userEvent.type(screen.getByLabelText("Requests per part of the day"), "12");
    await userEvent.click(screen.getByRole("button", { name: "Save hours" }));
    await waitFor(() => expect(m.setClinicSchedule).toHaveBeenCalledTimes(1));
    const [partner, rows] = m.setClinicSchedule.mock.calls[0]!;
    expect(partner).toBe("p1");
    expect(rows).toHaveLength(21);
    expect(rows.find((r: { weekday: number; slot: string }) => r.weekday === 6 && r.slot === "morning").capacity).toBe(0);
    expect(rows.find((r: { weekday: number; slot: string }) => r.weekday === 0 && r.slot === "evening").capacity).toBe(12);
    expect(await screen.findByText(/Patients now see these hours/)).toBeTruthy();
  });

  it("will not save a number outside 1 to 200", async () => {
    render(<ClinicScheduleCard partnerId="p1" />);
    const input = await screen.findByLabelText("Requests per part of the day");
    await userEvent.clear(input);
    await userEvent.type(input, "0");
    expect((screen.getByRole("button", { name: "Save hours" }) as HTMLButtonElement).disabled).toBe(true);
    await userEvent.clear(input);
    await userEvent.type(input, "201");
    expect((screen.getByRole("button", { name: "Save hours" }) as HTMLButtonElement).disabled).toBe(true);
    expect(m.setClinicSchedule).not.toHaveBeenCalled();
  });

  it("loads a saved schedule, and Open every day sends an empty list", async () => {
    m.getClinicSchedule.mockResolvedValue({ custom: true, rows: [{ weekday: 0, slot: "morning", capacity: 5 }] });
    render(<ClinicScheduleCard partnerId="p1" />);
    const monMorning = await screen.findByTestId("hours-0-morning");
    expect(monMorning.getAttribute("aria-checked")).toBe("true");
    expect(screen.getByTestId("hours-0-evening").getAttribute("aria-checked")).toBe("false");
    expect((screen.getByLabelText("Requests per part of the day") as HTMLInputElement).value).toBe("5");
    await userEvent.click(screen.getByRole("button", { name: "Open every day" }));
    await waitFor(() => expect(m.setClinicSchedule).toHaveBeenCalledWith("p1", []));
    expect(await screen.findByText("Done. You are open every day.")).toBeTruthy();
    expect(screen.getByTestId("hours-0-evening").getAttribute("aria-checked")).toBe("true");
  });

  it("says plainly when saving fails", async () => {
    m.setClinicSchedule.mockRejectedValue(new Error("boom"));
    render(<ClinicScheduleCard partnerId="p1" />);
    await userEvent.click(await screen.findByRole("button", { name: "Save hours" }));
    expect(await screen.findByRole("alert")).toBeTruthy();
  });
});
