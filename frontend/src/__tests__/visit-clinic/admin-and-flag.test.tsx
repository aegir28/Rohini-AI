// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({
  health: vi.fn(),
  addMember: vi.fn(),
  setPlan: vi.fn(),
  getAdminStatus: vi.fn(),
  adminListClinicApplications: vi.fn(),
  adminListPartners: vi.fn(),
  adminSetPartnerPhoneVerified: vi.fn(),
  adminSetPartnerLocation: vi.fn(),
  adminClearPartnerReports: vi.fn(),
  adminDecideClinicApplication: vi.fn(),
  getMyClinics: vi.fn(),
}));
vi.mock("@/lib/api/visit-clinic", () => ({ visitClinicApi: { adminBookingHealth: m.health, adminAddMember: m.addMember, adminSetPlan: m.setPlan } }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});
vi.mock("@/features/family/language", () => ({ useUiLang: () => "en" }));
vi.mock("@/components/clinic-v2/clinic-v2", () => ({ ClinicV2: () => <div data-testid="v2" /> }));
vi.mock("@/components/appointments/apply-clinic", () => ({ ApplyClinic: () => <div /> }));
vi.mock("@/components/appointments/clinic-appointments", () => ({ ClinicAppointments: () => <div /> }));
vi.mock("@/components/appointments/clinic-today", () => ({ ClinicToday: () => <div data-testid="legacy-today" /> }));
vi.mock("@/components/clinic/clinic-billing", () => ({ ClinicBillingCard: () => <div /> }));
vi.mock("@/components/clinic/clinic-schedule", () => ({ ClinicScheduleCard: () => <div /> }));
vi.mock("@/features/clinic/hooks", () => ({
  useMyClinics: () => ({ status: "success", data: [{ id: "p1", code: "C", label: "Clinic", kind: "clinic", subscriptionStatus: "active", accepting: true }] }),
  useClinicStats: () => ({ status: "loading", data: undefined }),
  useClinicInbox: () => ({ status: "loading", data: undefined }),
}));

import { PartnersConsole } from "@/components/admin/partners-console";
import { ClinicWorkspace } from "@/components/clinic/clinic-workspace";

const PARTNER = { id: "p1", code: "AAROGYA", label: "Aarogya Clinic", active: true, subscriptionStatus: "trial" as const, featured: false, hidden: false, phoneVerified: false, recentReports: 0 };

beforeEach(() => {
  m.health.mockReset().mockResolvedValue({ days: 30, clinics: [{ partnerId: "p1", clinicLabel: "Aarogya Clinic", requests: 10, answeredWithin24h: 7, unanswered: 2, confirmed: 5, declined: 1, cancelled: 1, expired: 2, completed: 3, noShow: 1 }] });
  m.addMember.mockReset().mockResolvedValue(undefined);
  m.setPlan.mockReset().mockResolvedValue(undefined);
  m.getAdminStatus.mockReset().mockResolvedValue(true);
  m.adminListClinicApplications.mockReset().mockResolvedValue([]);
  m.adminListPartners.mockReset().mockResolvedValue([PARTNER]);
});
afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
});

describe("the flag", () => {
  it("off (default): today's workspace, not the new dashboard", () => {
    render(<ClinicWorkspace />);
    expect(screen.queryByTestId("v2")).toBeNull();
    expect(screen.getByTestId("legacy-today")).toBeTruthy();
  });
  it("on: the new dashboard", () => {
    vi.stubEnv("NEXT_PUBLIC_VISIT_FLOW_ENABLED", "1");
    render(<ClinicWorkspace />);
    expect(screen.getByTestId("v2")).toBeTruthy();
    expect(screen.queryByTestId("legacy-today")).toBeNull();
  });
});

describe("owner console", () => {
  it("flag off: no booking-health view and no new owner tools", async () => {
    render(<PartnersConsole />);
    await screen.findByTestId("partner-row");
    expect(screen.queryByTestId("booking-health")).toBeNull();
    expect(screen.queryByTestId("owner-tools")).toBeNull();
    expect(m.health).not.toHaveBeenCalled();
  });
  it("flag on: shows counts per clinic with the answer rate, and no ranking or score", async () => {
    vi.stubEnv("NEXT_PUBLIC_VISIT_FLOW_ENABLED", "1");
    render(<PartnersConsole />);
    const row = await screen.findByTestId("health-row");
    expect(row.textContent).toContain("Aarogya Clinic");
    expect(within(row).getByTestId("health-main").textContent).toContain("Unanswered 2");
    expect(within(row).getByTestId("health-main").textContent).toContain("70% answered within 24 hours");
    expect(screen.getByTestId("booking-health").textContent).toContain("not a quality score and not a ranking");
    await userEvent.click(screen.getByRole("button", { name: "Last 90 days" }));
    await waitFor(() => expect(m.health).toHaveBeenCalledWith(90));
  });
  it("flag on: adds an existing account as owner and sets the flat plan", async () => {
    vi.stubEnv("NEXT_PUBLIC_VISIT_FLOW_ENABLED", "1");
    render(<PartnersConsole />);
    const tools = await screen.findByTestId("owner-tools");
    const user = userEvent.setup();
    await user.click(within(tools).getByText(/Owner tools for/));
    await user.type(within(tools).getByLabelText(/Give an existing account access/), "doc@example.com");
    await user.click(within(tools).getByRole("button", { name: "Add as owner" }));
    await waitFor(() => expect(m.addMember).toHaveBeenCalledWith("p1", "doc@example.com"));
    expect(await within(tools).findByText(/They are an owner/)).toBeTruthy();
    expect((within(tools).getByRole("button", { name: "Set plan" }) as HTMLButtonElement).disabled).toBe(true);
    await user.type(within(tools).getByLabelText("Flat monthly price (rupees)"), "999");
    await user.click(within(tools).getByRole("button", { name: "Set plan" }));
    await waitFor(() => expect(m.setPlan).toHaveBeenCalledWith("p1", { subscriptionTier: "clinic", monthlyPriceInr: 999, subscriptionStatus: "active" }));
  });
  it("keeps the phone-verified and location buttons that already exist", async () => {
    render(<PartnersConsole />);
    await screen.findByTestId("partner-row");
    expect(screen.getByRole("button", { name: "Phone answered" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Save location" })).toBeTruthy();
  });
});
