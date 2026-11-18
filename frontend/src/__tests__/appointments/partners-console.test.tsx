// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { parseLatLng } from "@/lib/admin/parse-location";

const m = vi.hoisted(() => ({
  getAdminStatus: vi.fn(),
  adminListClinicApplications: vi.fn(),
  adminDecideClinicApplication: vi.fn(),
  adminListPartners: vi.fn(),
  adminSetPartnerLocation: vi.fn(),
  adminSetPartnerPhoneVerified: vi.fn(),
  adminClearPartnerReports: vi.fn(),
}));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});

import { PartnersConsole } from "@/components/admin/partners-console";

const APP = { id: "a1", label: "Aarogya Clinic", kind: "clinic" as const, city: "Indore", phone: "+918305420837", status: "pending" as const, applicantEmail: "doc@example.com", createdAt: "2026-11-18T10:00:00Z" };
const PARTNER = { id: "p1", code: "AAROGYA", label: "Aarogya Clinic", active: true, subscriptionStatus: "trial" as const, trialEndsAt: "2026-12-18T00:00:00Z", featured: false, hidden: true, phoneVerified: false, recentReports: 3 };

beforeEach(() => {
  m.getAdminStatus.mockReset().mockResolvedValue(true);
  m.adminListClinicApplications.mockReset().mockResolvedValue([APP]);
  m.adminListPartners.mockReset().mockResolvedValue([PARTNER]);
  m.adminDecideClinicApplication.mockReset().mockResolvedValue("p1");
  for (const f of [m.adminSetPartnerLocation, m.adminSetPartnerPhoneVerified, m.adminClearPartnerReports]) f.mockReset().mockResolvedValue(undefined);
});
afterEach(() => cleanup());

describe("parseLatLng", () => {
  it("reads what Google Maps gives, and refuses anything that is not a real place", () => {
    expect(parseLatLng("22.7196, 75.8577")).toEqual({ lat: 22.7196, lng: 75.8577 });
    expect(parseLatLng("  22.7196 75.8577 ")).toEqual({ lat: 22.7196, lng: 75.8577 });
    expect(parseLatLng("22.7196")).toBeNull();
    expect(parseLatLng("22.7, 75.8, 3")).toBeNull();
    expect(parseLatLng("north, east")).toBeNull();
    expect(parseLatLng("91, 10")).toBeNull();
    expect(parseLatLng("10, 181")).toBeNull();
    expect(parseLatLng("")).toBeNull();
  });
});

describe("PartnersConsole", () => {
  it("is for the owner only", async () => {
    m.getAdminStatus.mockResolvedValue(false);
    render(<PartnersConsole />);
    expect(await screen.findByText("This page is for the owner of Rohini AI.")).toBeTruthy();
    expect(screen.queryByTestId("application-card")).toBeNull();
  });

  it("shows what to check about an application, with the phone to call", async () => {
    render(<PartnersConsole />);
    const card = await screen.findByTestId("application-card");
    expect(within(card).getByText("Aarogya Clinic")).toBeTruthy();
    expect(within(card).getByRole("link", { name: "+918305420837" }).getAttribute("href")).toBe("tel:+918305420837");
    expect(within(card).getByText(/Registration no.: not given/)).toBeTruthy();
    expect(within(card).getByText(/doc@example.com/)).toBeTruthy();
  });

  it("approves with a code, a place on the map and a verified phone", async () => {
    render(<PartnersConsole />);
    const card = await screen.findByTestId("application-card");
    await userEvent.type(within(card).getByLabelText(/Code for the sign/), "aarogya");
    await userEvent.type(within(card).getByLabelText(/Place on the map/), "22.7196, 75.8577");
    await userEvent.click(within(card).getByTestId("called-checkbox"));
    await userEvent.click(within(card).getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(m.adminDecideClinicApplication).toHaveBeenCalledWith("a1", { approve: true, code: "AAROGYA", lat: 22.7196, lng: 75.8577, phoneVerified: true }));
    expect(await screen.findByTestId("application-done")).toBeTruthy();
  });

  it("does not mark a phone as verified without a place, and refuses a place that is not two numbers", async () => {
    render(<PartnersConsole />);
    const card = await screen.findByTestId("application-card");
    await userEvent.type(within(card).getByLabelText(/Place on the map/), "near the market");
    expect(within(card).getByRole("alert").textContent).toContain("not a latitude and longitude");
    expect((within(card).getByRole("button", { name: "Approve" }) as HTMLButtonElement).disabled).toBe(true);
    await userEvent.clear(within(card).getByLabelText(/Place on the map/));
    await userEvent.click(within(card).getByTestId("called-checkbox"));
    await userEvent.click(within(card).getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(m.adminDecideClinicApplication).toHaveBeenCalled());
    expect(m.adminDecideClinicApplication.mock.calls[0]![1].phoneVerified).toBe(false);
  });

  it("rejects without creating anything", async () => {
    render(<PartnersConsole />);
    await userEvent.click(await screen.findByRole("button", { name: "Reject" }));
    await waitFor(() => expect(m.adminDecideClinicApplication).toHaveBeenCalledWith("a1", { approve: false, code: undefined, lat: undefined, lng: undefined, phoneVerified: false }));
    expect((await screen.findByTestId("application-done")).textContent).toContain("Rejected");
  });

  it("says plainly when a decision did not go through", async () => {
    m.adminDecideClinicApplication.mockRejectedValueOnce(new Error("NOT_FOUND"));
    render(<PartnersConsole />);
    await userEvent.click(await screen.findByRole("button", { name: "Approve" }));
    expect((await screen.findByRole("alert")).textContent).toContain("did not go through");
  });

  it("flags a partner that needs a look and lets the owner fix it", async () => {
    render(<PartnersConsole />);
    const row = await screen.findByTestId("partner-row");
    expect(within(row).getByText("Hidden by patient reports")).toBeTruthy();
    expect(within(row).getByText("3 reports in 30 days")).toBeTruthy();
    expect(within(row).getByText("Phone not verified")).toBeTruthy();
    await userEvent.click(within(row).getByRole("button", { name: "Phone answered" }));
    await waitFor(() => expect(m.adminSetPartnerPhoneVerified).toHaveBeenCalledWith("p1", true));
    await userEvent.click(within(row).getByRole("button", { name: "Clear reports" }));
    await waitFor(() => expect(m.adminClearPartnerReports).toHaveBeenCalledWith("p1"));
    const save = within(row).getByRole("button", { name: "Save location" }) as HTMLButtonElement;
    expect(save.disabled).toBe(true);
    await userEvent.type(within(row).getByLabelText("Location for Aarogya Clinic"), "22.7196 75.8577");
    await userEvent.click(save);
    await waitFor(() => expect(m.adminSetPartnerLocation).toHaveBeenCalledWith("p1", 22.7196, 75.8577));
  });
});
