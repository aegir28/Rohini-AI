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
import { afterStart, isOutOfCredits, openBuyCredits } from "@/features/credits/hooks";

const PACKS = [
  { id: "pack_1", credits: 1, pricePaise: 5000, label: "1 credit" },
  { id: "pack_5", credits: 5, pricePaise: 22500, label: "5 credits" },
];
const summary = { balance: 0, canBuy: true, packs: PACKS, recent: [] };
const order = { orderId: "order_A1", keyId: "rzp_test_x", amountPaise: 22500, currency: "INR" as const, quantity: 5 };
const proof = { razorpayOrderId: "order_A1", razorpayPaymentId: "pay_1", razorpaySignature: "sig" };

beforeEach(() => {
  mocks.getCredits.mockReset().mockResolvedValue(summary);
  mocks.createCreditOrder.mockReset().mockResolvedValue(order);
  mocks.confirmCreditPayment.mockReset().mockResolvedValue({ balance: 5, added: 5 });
  mocks.openCheckout.mockReset();
});
afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
});

const open = async () => {
  render(<BuyCreditsDialog />);
  await act(async () => openBuyCredits());
  await screen.findByRole("dialog");
};

describe("buying credits", () => {
  it("lists the packs the server sells with the server's prices, and the total follows the pick", async () => {
    const user = userEvent.setup();
    await open();
    expect(await screen.findByRole("radio", { name: /1 credit/ })).toBeTruthy();
    expect(screen.getByText("₹50")).toBeTruthy();
    expect(screen.getByText("₹225")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Pay ₹50" })).toBeTruthy(); // the first pack is picked
    await user.click(screen.getByRole("radio", { name: /5 credits/ }));
    expect(screen.getByRole("button", { name: "Pay ₹225" })).toBeTruthy();
  });

  it("says calmly to add credits when the balance is zero", async () => {
    await open();
    expect(await screen.findByText("Add credits to continue.")).toBeTruthy();
  });

  it("asks for the picked pack by id, opens the payment window, then asks the server to confirm with the proof", async () => {
    const user = userEvent.setup();
    mocks.openCheckout.mockResolvedValue({ status: "paid", proof });
    await open();
    await user.click(await screen.findByRole("radio", { name: /5 credits/ }));
    await user.click(screen.getByRole("button", { name: "Pay ₹225" }));
    await waitFor(() => expect(mocks.confirmCreditPayment).toHaveBeenCalledWith(proof));
    expect(mocks.createCreditOrder).toHaveBeenCalledWith("pack_5"); // an id, never an amount
    expect(await screen.findByText("Done. 5 added.")).toBeTruthy();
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

  it("says it is still confirming (never an error) when the server could not confirm yet", async () => {
    const user = userEvent.setup();
    mocks.openCheckout.mockResolvedValue({ status: "paid", proof });
    mocks.confirmCreditPayment.mockRejectedValue({ status: 400, code: "PAYMENT_INVALID", message: "We could not confirm this payment." });
    await open();
    await user.click(await screen.findByRole("button", { name: "Pay ₹50" }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toMatch(/could not confirm your payment yet/i);
    expect(alert.textContent).not.toMatch(/PAYMENT_INVALID|400/);
  });

  it.each([
    ["an unknown pack", { status: 422, code: "VALIDATION_ERROR", message: "That option is not available." }],
    ["a server problem", { status: 500, code: "INTERNAL_ERROR", message: "boom" }],
  ])("shows a calm sentence, never a code, for %s", async (_name, error) => {
    const user = userEvent.setup();
    mocks.createCreditOrder.mockRejectedValue(error);
    await open();
    await user.click(await screen.findByRole("button", { name: "Pay ₹50" }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toMatch(/did not go through/i);
    expect(alert.textContent).not.toMatch(/VALIDATION_ERROR|INTERNAL_ERROR|422|500|boom/);
  });

  it("says buying is unavailable (calmly) when the server answers 503", async () => {
    const user = userEvent.setup();
    mocks.createCreditOrder.mockRejectedValue({ status: 503, code: "PAYMENTS_UNAVAILABLE", message: "Payments are not available right now." });
    await open();
    await user.click(await screen.findByRole("button", { name: "Pay ₹50" }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toMatch(/not available right now/i);
    expect(alert.textContent).not.toMatch(/PAYMENTS_UNAVAILABLE|503/);
  });

  it.each([
    ["the server says buying is off", { ...summary, canBuy: false, packs: [] }],
    ["no packs are on sale", { ...summary, packs: [] }],
  ])("does not offer paying when %s", async (_name, data) => {
    mocks.getCredits.mockResolvedValue(data);
    await open();
    await waitFor(() => expect((screen.getByRole("button", { name: /^Pay/ }) as HTMLButtonElement).disabled).toBe(true));
    expect(screen.getByRole("alert").textContent).toMatch(/not available right now/i);
    expect(screen.queryByRole("radio")).toBeNull();
  });
});

describe("a build that cannot sell credits", () => {
  it.each([
    ["the app build", { NEXT_PUBLIC_TARGET: "app" }],
    ["a build with the buy flag off", { NEXT_PUBLIC_BUY_CREDITS: "false" }],
  ])("%s renders no buying window, even when asked to open one", async (_name, env) => {
    for (const [key, value] of Object.entries(env)) vi.stubEnv(key, value);
    render(<BuyCreditsDialog />);
    await act(async () => openBuyCredits());
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(mocks.getCredits).not.toHaveBeenCalled();
  });

  it("does not claim to have opened a buying window when out of credits (the caller shows its own message)", () => {
    vi.stubEnv("NEXT_PUBLIC_TARGET", "app");
    expect(afterStart({ code: "INSUFFICIENT_CREDITS", status: 402 })).toBe(false);
  });
});

describe("running out of credits", () => {
  it("is recognised from the server's error code", () => {
    expect(isOutOfCredits({ code: "INSUFFICIENT_CREDITS", status: 402 })).toBe(true);
    expect(isOutOfCredits({ code: "CONFLICT" })).toBe(false);
    expect(isOutOfCredits(null)).toBe(false);
  });

  it("opens the buying window on the website", async () => {
    render(<BuyCreditsDialog />);
    await act(async () => {
      expect(afterStart({ code: "INSUFFICIENT_CREDITS", status: 402 })).toBe(true);
    });
    expect(await screen.findByRole("dialog")).toBeTruthy();
  });
});
