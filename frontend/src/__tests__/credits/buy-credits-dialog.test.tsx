// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { act } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  getCredits: vi.fn(),
  createCreditOrder: vi.fn(),
  confirmCreditPayment: vi.fn(),
  openCheckout: vi.fn(),
}));

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { getCredits: mocks.getCredits, createCreditOrder: mocks.createCreditOrder, confirmCreditPayment: mocks.confirmCreditPayment } };
});
vi.mock("@/features/credits/checkout", () => ({ openCheckout: mocks.openCheckout }));
vi.mock("@/features/auth/auth-context", () => ({ useAuth: () => ({ user: { email: "me@example.test" } }) }));

import { BuyCreditsDialog } from "@/components/credits/buy-credits-dialog";
import { openBuyCredits, isOutOfCredits } from "@/features/credits/hooks";

const summary = { balance: 0, priceInr: 50, maxPerOrder: 20, canBuy: true, recent: [] };
const order = { orderId: "order_A1", keyId: "rzp_test_x", amountPaise: 10000, currency: "INR" as const, quantity: 2 };

beforeEach(() => {
  mocks.getCredits.mockReset().mockResolvedValue(summary);
  mocks.createCreditOrder.mockReset().mockResolvedValue(order);
  mocks.confirmCreditPayment.mockReset().mockResolvedValue({ balance: 2, added: 2 });
  mocks.openCheckout.mockReset();
});
afterEach(cleanup);

const open = async () => {
  render(<BuyCreditsDialog />);
  await act(async () => openBuyCredits());
  await screen.findByText("Add credits", { selector: "[data-slot=dialog-title]" }).catch(() => screen.findByRole("dialog"));
};

describe("buying credits", () => {
  it("shows the price at ₹50 a credit and the total for the quantity", async () => {
    const user = userEvent.setup();
    await open();
    expect(await screen.findByText("₹50 per credit")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Pay ₹50" })).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "More" }));
    expect(screen.getByRole("button", { name: "Pay ₹100" })).toBeTruthy();
  });

  it("creates the order, opens the payment window, then asks the server to confirm with the proof", async () => {
    const user = userEvent.setup();
    mocks.openCheckout.mockResolvedValue({ status: "paid", proof: { razorpayOrderId: "order_A1", razorpayPaymentId: "pay_1", razorpaySignature: "sig" } });
    await open();
    await user.click(await screen.findByRole("button", { name: "More" }));
    await user.click(screen.getByRole("button", { name: "Pay ₹100" }));
    await waitFor(() => expect(mocks.confirmCreditPayment).toHaveBeenCalledWith({ razorpayOrderId: "order_A1", razorpayPaymentId: "pay_1", razorpaySignature: "sig" }));
    expect(mocks.createCreditOrder).toHaveBeenCalledWith(2);
    expect(await screen.findByText("Done. 2 added.")).toBeTruthy();
  });

  it("adds nothing when the payment window is closed without paying", async () => {
    const user = userEvent.setup();
    mocks.openCheckout.mockResolvedValue({ status: "closed" });
    await open();
    await user.click(await screen.findByRole("button", { name: "Pay ₹50" }));
    await waitFor(() => expect(mocks.openCheckout).toHaveBeenCalled());
    expect(mocks.confirmCreditPayment).not.toHaveBeenCalled();
    expect(await screen.findByRole("button", { name: "Pay ₹50" })).toBeTruthy();
  });

  it("says so calmly when a payment fails, with no code or provider words", async () => {
    const user = userEvent.setup();
    mocks.openCheckout.mockResolvedValue({ status: "failed" });
    await open();
    await user.click(await screen.findByRole("button", { name: "Pay ₹50" }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toMatch(/did not go through/i);
    expect(mocks.confirmCreditPayment).not.toHaveBeenCalled();
  });

  it("does not offer paying when buying is not available", async () => {
    mocks.getCredits.mockResolvedValue({ ...summary, canBuy: false });
    await open();
    await waitFor(() => expect((screen.getByRole("button", { name: "Pay ₹50" }) as HTMLButtonElement).disabled).toBe(true));
  });
});

describe("running out of credits", () => {
  it("is recognised from the server's error code", () => {
    expect(isOutOfCredits({ code: "INSUFFICIENT_CREDITS", status: 402 })).toBe(true);
    expect(isOutOfCredits({ code: "CONFLICT" })).toBe(false);
    expect(isOutOfCredits(null)).toBe(false);
  });
});
