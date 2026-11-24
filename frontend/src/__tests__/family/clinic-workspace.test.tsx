// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({
  getMyClinics: vi.fn(),
  getClinicStats: vi.fn(),
  getClinicBilling: vi.fn(),
  getClinicInbox: vi.fn(),
  getClinicAppointments: vi.fn(),
  getMyClinicApplication: vi.fn(),
}));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});

import { ClinicWorkspace } from "@/components/clinic/clinic-workspace";

const CLINIC = {
  id: "c1",
  code: "CLINICA1",
  label: "City Clinic",
  kind: "clinic" as const,
  subscriptionTier: "clinic" as const,
  subscriptionStatus: "trial" as const,
  trialDaysLeft: 23,
  accepting: true,
};
const STATS = {
  received: 12,
  opened: 9,
  estimatedMinutesSaved: 18,
  nearbyViewed: 0,
  nearbyCalled: 0,
  nearbyDirections: 0,
  nearbyBooked: 0,
};

beforeEach(() => {
  m.getMyClinics.mockReset().mockResolvedValue([CLINIC]);
  m.getClinicStats.mockReset().mockResolvedValue(STATS);
  m.getClinicBilling.mockReset().mockResolvedValue({ subscriptionStatus: "trial", graceDays: 7, invoices: [] });
  m.getClinicInbox.mockReset().mockResolvedValue([]);
  m.getClinicAppointments.mockReset().mockResolvedValue([]);
  m.getMyClinicApplication.mockReset().mockResolvedValue(null);
});
afterEach(() => cleanup());

describe("ClinicWorkspace", () => {
  it("shows the trial days left, the clinic's numbers, and says the minutes are an estimate", async () => {
    render(<ClinicWorkspace />);
    expect(await screen.findByText("City Clinic")).toBeTruthy();
    expect(screen.getByTestId("clinic-status").textContent).toBe("Free trial: 23 days left");
    expect(await screen.findByTestId("stat-received")).toBeTruthy();
    expect(within(screen.getByTestId("stat-received")).getByText("12")).toBeTruthy();
    expect(within(screen.getByTestId("stat-opened")).getByText("9")).toBeTruthy();
    expect(within(screen.getByTestId("stat-saved")).getByText("18")).toBeTruthy();
    expect(screen.getByText(/An estimate, not a measurement/)).toBeTruthy();
  });

  it("says plainly when the trial is over and patients can no longer send cases", async () => {
    m.getMyClinics.mockResolvedValue([{ ...CLINIC, accepting: false, trialDaysLeft: 0 }]);
    render(<ClinicWorkspace />);
    expect(await screen.findByText(/free trial has ended/)).toBeTruthy();
  });

  it("shows a paid clinic as active and a cancelled one as not taking cases", async () => {
    m.getMyClinics.mockResolvedValue([{ ...CLINIC, subscriptionStatus: "active" as const, trialDaysLeft: undefined }]);
    render(<ClinicWorkspace />);
    expect(await screen.findByText("Plan active")).toBeTruthy();
    cleanup();
    m.getMyClinics.mockResolvedValue([{ ...CLINIC, subscriptionStatus: "cancelled" as const, accepting: false }]);
    render(<ClinicWorkspace />);
    expect(await screen.findByText(/Plan cancelled/)).toBeTruthy();
  });

  it("points patients at Google Play (there is no website), with the clinic's code beside it", async () => {
    render(<ClinicWorkspace />);
    expect((await screen.findByTestId("clinic-code")).textContent).toContain("CLINICA1");
    const link = screen.getByTestId("clinic-link").textContent ?? "";
    expect(link).toBe("https://play.google.com/store/apps/details?id=ai.rohini.app&referrer=clinic%3DCLINICA1");
    expect(link).not.toContain("localhost"); // inside the app the page's own address is the phone's: a dead link
    const wa = screen.getByRole("link", { name: /Share on WhatsApp/ });
    const text = decodeURIComponent(wa.getAttribute("href") ?? "");
    expect(wa.getAttribute("href")).toContain("https://wa.me/?text=");
    expect(text).toContain("play.google.com");
    expect(text).toContain("CLINICA1"); // the code to type once the app is installed
    expect(text).toContain("City Clinic");
  });

  it("lists the cases patients sent, newest first, marking the unopened ones new", async () => {
    const now = Date.now();
    m.getClinicInbox.mockResolvedValue([
      { id: "i1", receivedAt: new Date(now - 20 * 60_000).toISOString(), opened: false, patientLabel: "Asha K, ends 1122" },
      { id: "i2", receivedAt: new Date(now - 3 * 3_600_000).toISOString(), opened: true },
    ]);
    render(<ClinicWorkspace />);
    const items = await screen.findAllByTestId("inbox-item");
    expect(items).toHaveLength(2);
    expect(within(items[0]!).getByText("New")).toBeTruthy();
    expect(within(items[1]!).getByText("Opened")).toBeTruthy();
    expect(within(items[0]!).getByRole("link", { name: "Open case" }).getAttribute("href")).toBe("/clinic/c1/i1");
    // Only what the patient chose to type is shown; with nothing typed it says "A patient", never a name from their account.
    expect(within(items[0]!).getByTestId("inbox-label").textContent).toBe("Asha K, ends 1122");
    expect(within(items[1]!).getByTestId("inbox-label").textContent).toBe("A patient");
  });

  it("explains an empty inbox", async () => {
    render(<ClinicWorkspace />);
    expect(await screen.findByText(/Nothing yet\. Share your link at reception/)).toBeTruthy();
  });

  it("offers registration to an account that belongs to no clinic, instead of a dead end", async () => {
    m.getMyClinics.mockResolvedValue([]);
    render(<ClinicWorkspace />);
    expect(await screen.findByTestId("apply-form")).toBeTruthy();
    expect(m.getClinicStats).not.toHaveBeenCalled();
  });

  it("shows an application's progress to an account that has applied", async () => {
    m.getMyClinics.mockResolvedValue([]);
    m.getMyClinicApplication.mockResolvedValue({ id: "a", label: "Aarogya Clinic", status: "pending", createdAt: "2026-11-18T10:00:00Z" });
    render(<ClinicWorkspace />);
    expect((await screen.findByTestId("apply-status")).textContent).toContain("Nothing is listed until then");
  });

  it("shows the clinic's appointment requests alongside its numbers", async () => {
    m.getClinicAppointments.mockResolvedValue([
      { id: "r1", date: "2026-11-21", slot: "morning", isNewPatient: true, status: "requested", createdAt: "2026-11-18T10:00:00Z", patientLabel: "Asha K" },
    ]);
    render(<ClinicWorkspace />);
    expect(await screen.findByText("Appointment requests")).toBeTruthy();
    expect(await screen.findByText("Asha K")).toBeTruthy();
  });
});
