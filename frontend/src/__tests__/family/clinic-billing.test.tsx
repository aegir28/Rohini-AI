// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({ getClinicBilling: vi.fn(), confirmClinicPlaySubscription: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});
const bridge = vi.hoisted(() => ({
  available: vi.fn(),
  subscriptionProduct: vi.fn(),
  subscribe: vi.fn(),
}));
vi.mock("@/features/credits/google-play-bridge", () => ({ playBilling: bridge }));
const lang = vi.hoisted(() => ({ value: "en" as "en" | "hi" | "hinglish" }));
vi.mock("@/features/family/language", async () => {
  const actual = await vi.importActual<typeof import("@/features/family/language")>("@/features/family/language");
  return { ...actual, useUiLang: () => lang.value };
});

import { ClinicBillingCard } from "@/components/clinic/clinic-billing";

const TRIAL = { subscriptionStatus: "trial", trialEndsAt: "2026-12-20T00:00:00Z", graceDays: 7, invoices: [] };
const WITH_PLAY = { ...TRIAL, playProductId: "clinic_monthly", playAccountId: "a".repeat(64), manageUrl: "https://play.google.com/store/account/subscriptions?sku=clinic_monthly&package=ai.rohini.app" };

beforeEach(() => {
  lang.value = "en";
  m.getClinicBilling.mockReset().mockResolvedValue(TRIAL);
  m.confirmClinicPlaySubscription.mockReset().mockResolvedValue("active");
  bridge.available.mockReset().mockReturnValue(false);
  bridge.subscriptionProduct.mockReset().mockResolvedValue({ productId: "clinic_monthly", price: "PRICE-FROM-GOOGLE" });
  bridge.subscribe.mockReset().mockResolvedValue({ status: "purchased", productId: "clinic_monthly", token: "tok-123456789" });
});
afterEach(() => cleanup());

describe("ClinicBillingCard", () => {
  it("shows the trial end, that the trial is once, and how to pay without any card form or price", async () => {
    render(<ClinicBillingCard partnerId="c1" />);
    const status = await screen.findByTestId("billing-status");
    expect(status.textContent).toContain("Free trial ends on");
    expect(status.textContent).toContain("given once");
    expect(screen.getByTestId("billing-how").textContent).toContain("never sees or stores your card details");
    expect(screen.queryByTestId("billing-subscribe")).toBeNull();
    expect(screen.queryByTestId("billing-price")).toBeNull();
    expect(document.querySelector("input")).toBeNull();
    expect(document.body.textContent).not.toMatch(/1,?999/);
  });

  it("offers Subscribe with Google's own price text inside the app, and reports the purchase to the server", async () => {
    m.getClinicBilling.mockResolvedValue(WITH_PLAY);
    bridge.available.mockReturnValue(true);
    render(<ClinicBillingCard partnerId="c1" />);
    expect((await screen.findByTestId("billing-price")).textContent).toContain("PRICE-FROM-GOOGLE");
    fireEvent.click(await screen.findByTestId("billing-subscribe"));
    await waitFor(() => expect(m.confirmClinicPlaySubscription).toHaveBeenCalledWith("c1", "clinic_monthly", "tok-123456789"));
    expect(bridge.subscribe).toHaveBeenCalledWith("clinic_monthly", "a".repeat(64));
    expect((await screen.findByTestId("billing-notice")).textContent).toBe("Your plan is active.");
  });

  it("says plainly when Google could not confirm, and changes nothing", async () => {
    m.getClinicBilling.mockResolvedValue(WITH_PLAY);
    bridge.available.mockReturnValue(true);
    m.confirmClinicPlaySubscription.mockRejectedValue(new Error("PAYMENT_INVALID"));
    render(<ClinicBillingCard partnerId="c1" />);
    fireEvent.click(await screen.findByTestId("billing-subscribe"));
    expect((await screen.findByTestId("billing-notice")).textContent).toContain("Nothing was changed");
  });

  it("does not offer Subscribe on the website (no Play shell) or while the switch is off, and never shows a price then", async () => {
    m.getClinicBilling.mockResolvedValue(WITH_PLAY);
    render(<ClinicBillingCard partnerId="c1" />);
    await screen.findByTestId("billing-status");
    expect(screen.queryByTestId("billing-subscribe")).toBeNull();
    expect(bridge.subscriptionProduct).not.toHaveBeenCalled();
  });

  it("shows the Manage link for a paid plan, and the paid-through date", async () => {
    m.getClinicBilling.mockResolvedValue({ ...WITH_PLAY, subscriptionStatus: "active", paidThrough: "2027-01-10T00:00:00Z" });
    render(<ClinicBillingCard partnerId="c1" />);
    const manage = await screen.findByTestId("billing-manage");
    expect(manage.getAttribute("href")).toContain("play.google.com/store/account/subscriptions");
    expect(screen.getByTestId("billing-status").textContent).toContain("Paid until");
  });

  it("tells a clinic in grace what to fix and by when", async () => {
    m.getClinicBilling.mockResolvedValue({ ...WITH_PLAY, subscriptionStatus: "past_due", graceEndsAt: "2026-12-05T00:00:00Z" });
    render(<ClinicBillingCard partnerId="c1" />);
    expect((await screen.findByTestId("billing-status")).textContent).toContain("Fix it in Google Play by");
  });

  it("lists invoices with amounts from the server and their state", async () => {
    m.getClinicBilling.mockResolvedValue({
      ...TRIAL,
      invoices: [{ id: "i1", invoiceNumber: "RAI/2026-27/00001", periodMonths: 1, totalPaise: 235882, status: "issued", createdAt: "2026-11-25T00:00:00Z" }],
    });
    render(<ClinicBillingCard partnerId="c1" />);
    const list = await screen.findByTestId("billing-invoices");
    expect(list.textContent).toContain("RAI/2026-27/00001");
    expect(list.textContent).toContain("2,358.82");
    expect(list.textContent).toContain("Waiting for payment");
  });

  it("speaks Hindi", async () => {
    lang.value = "hi";
    render(<ClinicBillingCard partnerId="c1" />);
    expect((await screen.findByTestId("billing-how")).textContent).toContain("कार्ड जानकारी");
    expect(screen.getByTestId("billing-status").textContent).toContain("मुफ़्त ट्रायल");
  });

  it("renders nothing for a clinic whose plan cannot be read", async () => {
    m.getClinicBilling.mockRejectedValue(new Error("NOT_FOUND"));
    const { container } = render(<ClinicBillingCard partnerId="c1" />);
    await new Promise((r) => setTimeout(r, 20));
    expect(container.querySelector("[data-testid=clinic-billing]")).toBeNull();
  });
});
