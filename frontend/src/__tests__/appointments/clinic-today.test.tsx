// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({ getClinicAppointments: vi.fn(), markClinicAppointmentAttendance: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});
vi.mock("next/link", () => ({ default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a> }));

import { ClinicToday, localDay, summarise } from "@/components/appointments/clinic-today";

const NOW = new Date(2026, 10, 20, 10, 0);
const row = (over: object) => ({ id: "r1", date: localDay(NOW), slot: "morning", isNewPatient: false, status: "confirmed", createdAt: "2026-11-18T10:00:00Z", ...over });

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(NOW);
  m.getClinicAppointments.mockReset();
  m.markClinicAppointmentAttendance.mockReset().mockResolvedValue(undefined);
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("summarise", () => {
  it("keeps today's confirmed ones, counts waiting requests and no-shows of the last 30 days only", () => {
    const items = [
      row({ id: "a" }),
      row({ id: "b", date: "2026-11-21" }), // tomorrow: not today
      row({ id: "c", status: "requested" }),
      row({ id: "d", date: "2026-11-01", attendance: "no_show" }), // 19 days ago: counts
      row({ id: "e", date: "2026-10-10", attendance: "no_show" }), // 41 days ago: does not
      row({ id: "f", date: "2026-11-10", attendance: "came" }),
    ] as never[];
    const s = summarise(items, NOW);
    expect(s.today.map((i) => i.id)).toEqual(["a"]);
    expect(s.waiting).toBe(1);
    expect(s.noShows).toBe(1);
  });
});

describe("ClinicToday", () => {
  it("groups today by part of the day with a new-patient tag and Open case only when a case was attached", async () => {
    m.getClinicAppointments.mockResolvedValue([
      row({ id: "a", slot: "evening", patientLabel: "Asha K", isNewPatient: true, linkId: "link-1" }),
      row({ id: "b", slot: "morning", patientLabel: "Ravi" }),
      row({ id: "c", date: "2026-11-25" }),
    ]);
    render(<ClinicToday partnerId="p1" requestsId="requests-p1" />);
    const morning = await screen.findByTestId("today-morning");
    expect(within(morning).getByText("Ravi")).toBeTruthy();
    expect(within(morning).queryByTestId("today-new")).toBeNull();
    expect(within(morning).queryByRole("link", { name: /Open the case/ })).toBeNull();
    const evening = screen.getByTestId("today-evening");
    expect(within(evening).getByTestId("today-new").textContent).toBe("New patient");
    expect(within(evening).getByRole("link", { name: /Open the case/ }).getAttribute("href")).toContain("link-1");
    expect(screen.queryByTestId("today-afternoon")).toBeNull();
    expect(screen.getAllByTestId("today-appointment")).toHaveLength(2); // the 25th is not today
  });

  it("marks Came and Did not come", async () => {
    m.getClinicAppointments.mockResolvedValue([row({ id: "a", patientLabel: "Asha K" }), row({ id: "b", patientLabel: "Ravi" })]);
    render(<ClinicToday partnerId="p1" requestsId="requests-p1" />);
    const rows = await screen.findAllByTestId("today-appointment");
    await userEvent.click(within(rows[0]!).getByRole("button", { name: "Came" }));
    await waitFor(() => expect(m.markClinicAppointmentAttendance).toHaveBeenCalledWith("p1", "a", "came"));
    await userEvent.click(within(rows[1]!).getByRole("button", { name: "Did not come" }));
    await waitFor(() => expect(m.markClinicAppointmentAttendance).toHaveBeenCalledWith("p1", "b", "no_show"));
  });

  it("shows an already marked appointment as a tag, with no buttons", async () => {
    m.getClinicAppointments.mockResolvedValue([row({ id: "a", attendance: "no_show" })]);
    render(<ClinicToday partnerId="p1" requestsId="requests-p1" />);
    expect((await screen.findByTestId("today-attendance")).textContent).toBe("Did not come");
    expect(screen.queryByRole("button", { name: "Came" })).toBeNull();
  });

  it("says plainly when marking fails", async () => {
    m.getClinicAppointments.mockResolvedValue([row({ id: "a" })]);
    m.markClinicAppointmentAttendance.mockRejectedValue(new Error("NOT_FOUND"));
    render(<ClinicToday partnerId="p1" requestsId="requests-p1" />);
    await userEvent.click(await screen.findByRole("button", { name: "Came" }));
    expect(await screen.findByRole("alert")).toBeTruthy();
  });

  it("has one line for the requests waiting that scrolls to the requests list, and the no-show tile", async () => {
    const target = document.createElement("section");
    target.id = "requests-p1";
    target.scrollIntoView = vi.fn();
    document.body.appendChild(target);
    m.getClinicAppointments.mockResolvedValue([
      row({ id: "a", status: "requested" }),
      row({ id: "b", status: "requested", date: "2026-11-22" }),
      row({ id: "c", date: "2026-11-05", attendance: "no_show" }),
      row({ id: "d", date: "2026-11-06", attendance: "no_show" }),
    ]);
    render(<ClinicToday partnerId="p1" requestsId="requests-p1" />);
    const line = await screen.findByTestId("today-waiting");
    expect(line.textContent).toBe("2 requests waiting for your answer");
    await userEvent.click(line);
    expect(target.scrollIntoView).toHaveBeenCalled();
    expect(within(screen.getByTestId("stat-noshow")).getByText("2")).toBeTruthy();
    expect(screen.getByText("Did not come, last 30 days")).toBeTruthy();
    expect(screen.getByTestId("today-empty").textContent).toBe("No confirmed appointments for today.");
    target.remove();
  });

  it("hides the waiting line when nothing waits and uses the singular for one", async () => {
    m.getClinicAppointments.mockResolvedValue([row({ id: "a" })]);
    const { unmount } = render(<ClinicToday partnerId="p1" requestsId="x" />);
    await screen.findByTestId("clinic-today");
    expect(screen.queryByTestId("today-waiting")).toBeNull();
    unmount();
    m.getClinicAppointments.mockResolvedValue([row({ id: "a", status: "requested" })]);
    render(<ClinicToday partnerId="p1" requestsId="x" />);
    expect((await screen.findByTestId("today-waiting")).textContent).toBe("1 request waiting for your answer");
  });
});
