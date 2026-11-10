// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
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


// These tests cover switching currency, so they run with both currencies on sale (the app itself sells rupees only).
vi.mock("@/features/credits/currency", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/features/credits/currency")>()), CURRENCIES: ["INR", "USD"] }));

const PACKS = [
  { id: "pack_1", credits: 1, label: "Single", prices: { INR: 9900, USD: 119 } },
  { id: "pack_3", credits: 3, label: "Family", prices: { INR: 49900, USD: 599 } },
  { id: "pack_10", credits: 10, label: "Care", prices: { INR: 139900, USD: 1699 } },
];
const summary = { balance: 3, canBuy: true, packs: PACKS, recent: [] };
const orderOf = (currency: "INR" | "USD") => ({
  orderId: "order_A1",
  keyId: "rzp_test_x",
  amountMinor: currency === "INR" ? 79900 : 799,
  currency,
  quantity: 5,
});
const proof = { razorpayOrderId: "order_A1", razorpayPaymentId: "pay_1", razorpaySignature: "sig" };

/** Where the phone is: India pays in rupees, anywhere else in dollars. */
const placeIn = (timeZone: string) =>
  vi.spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions").mockReturnValue({ timeZone } as Intl.ResolvedDateTimeFormatOptions);
const forgetCurrency = () => {
  try {
    window.localStorage.removeItem("jenny:currency");
  } catch {
    /* no storage here */
  }
};

beforeEach(() => {
  forgetCurrency();
  placeIn("Asia/Kolkata");
  mocks.getCredits.mockReset().mockResolvedValue(summary);
  mocks.createCreditOrder.mockReset().mockResolvedValue(orderOf("INR"));
  mocks.confirmCreditPayment.mockReset().mockResolvedValue({ balance: 8, added: 5 });
  mocks.openCheckout.mockReset();
});
afterEach(() => {
  cleanup();
  forgetCurrency();
  vi.restoreAllMocks();
  vi.unstubAllEnvs();
});

const open = async () => {
  render(<BuyCreditsDialog />);
  await act(async () => openBuyCredits());
  await screen.findByRole("dialog");
  await screen.findByTestId("plan-cards");
};
const buy = async (name: string) => userEvent.setup().click(await screen.findByRole("button", { name: `Buy ${name}` }));

describe("the plans window", () => {
  it("in India shows the four cards in rupees with the exact prices and says GST is included", async () => {
    await open();
    const dialog = within(screen.getByRole("dialog"));
    expect(dialog.getAllByRole("article")).toHaveLength(4);
    for (const price of ["₹0", "₹99", "₹499", "₹1,399"]) expect(dialog.getByText(price)).toBeTruthy();
    expect(dialog.getByText(/Prices in Indian rupees \(₹\)/)).toBeTruthy();
    expect(dialog.getByText("Prices include GST.")).toBeTruthy();
  });

  it("elsewhere shows dollars, with no GST wording and no rupee sign", async () => {
    vi.restoreAllMocks();
    placeIn("America/New_York");
    vi.spyOn(window.navigator, "language", "get").mockReturnValue("en-US");
    vi.spyOn(window.navigator, "languages", "get").mockReturnValue(["en-US"]);
    await open();
    const dialog = screen.getByRole("dialog");
    for (const price of ["$0", "$1.19", "$5.99", "$16.99"]) expect(within(dialog).getByText(price)).toBeTruthy();
    expect(within(dialog).getByText(/Prices in US dollars \(\$\)/)).toBeTruthy();
    expect(dialog.textContent).not.toMatch(/GST|₹/);
  });

  it("changes currency with the small link and shows the exact price in the other one", async () => {
    const user = userEvent.setup();
    await open();
    expect(screen.getByText("₹499")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Change currency" }));
    expect(screen.getByText("$5.99")).toBeTruthy();
    expect(screen.queryByText("₹499")).toBeNull();
    expect(screen.queryByText("Prices include GST.")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Change currency" }));
    expect(screen.getByText("₹499")).toBeTruthy();
  });

  it("shows what every plan includes, with the preparation-not-diagnosis line, and a per-report price on each paid card", async () => {
    await open();
    const dialog = within(screen.getByRole("dialog"));
    expect(dialog.getByRole("heading", { name: "Included in every plan" })).toBeTruthy();
    expect(dialog.queryByText("Save your report as a PDF")).toBeNull(); // there is no PDF download // the website lists the PDF download
    expect(dialog.getByText(/not a diagnosis/)).toBeTruthy();
    for (const line of ["₹99 per report", "₹166 per report", "₹140 per report"]) expect(dialog.getByText(line)).toBeTruthy();
  });

  it("says calmly to buy more reports when the balance is zero", async () => {
    mocks.getCredits.mockResolvedValue({ ...summary, balance: 0 });
    await open();
    expect(await screen.findByText("Buy more reports to continue.")).toBeTruthy();
  });

  it("never uses the word credit", async () => {
    mocks.getCredits.mockResolvedValue({ ...summary, balance: 0 });
    await open();
    expect(screen.getByRole("dialog").textContent).not.toMatch(/credit/i);
  });
});

describe("buying", () => {
  it.each([
    ["INR", "Asia/Kolkata"],
    ["USD", "America/New_York"],
  ] as const)("asks for the plan by id and the chosen currency (%s), never an amount, then confirms with the proof", async (currency, zone) => {
    vi.restoreAllMocks();
    placeIn(zone);
    vi.spyOn(window.navigator, "language", "get").mockReturnValue(currency === "INR" ? "en-IN" : "en-US");
    vi.spyOn(window.navigator, "languages", "get").mockReturnValue([currency === "INR" ? "en-IN" : "en-US"]);
    mocks.createCreditOrder.mockResolvedValue(orderOf(currency));
    mocks.openCheckout.mockResolvedValue({ status: "paid", proof });
    await open();
    await buy("Family");
    await waitFor(() => expect(mocks.confirmCreditPayment).toHaveBeenCalledWith(proof));
    expect(mocks.createCreditOrder).toHaveBeenCalledWith("pack_3", currency);
    expect(await screen.findByText("Done. 5 reports added.")).toBeTruthy();
  });

  it("adds nothing when the payment window is closed without paying", async () => {
    mocks.openCheckout.mockResolvedValue({ status: "closed" });
    await open();
    await buy("Single");
    await waitFor(() => expect(mocks.openCheckout).toHaveBeenCalled());
    expect(mocks.confirmCreditPayment).not.toHaveBeenCalled();
    expect(await screen.findByRole("button", { name: "Buy Single" })).toBeTruthy();
  });

  it("says so calmly when a payment fails, with no code or provider words", async () => {
    mocks.openCheckout.mockResolvedValue({ status: "failed" });
    await open();
    await buy("Single");
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toMatch(/did not go through/i);
    expect(mocks.confirmCreditPayment).not.toHaveBeenCalled();
  });

  it("says it is still confirming (never an error) when the server could not confirm yet", async () => {
    mocks.openCheckout.mockResolvedValue({ status: "paid", proof });
    mocks.confirmCreditPayment.mockRejectedValue({ status: 400, code: "PAYMENT_INVALID", message: "We could not confirm this payment." });
    await open();
    await buy("Single");
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toMatch(/could not confirm your payment yet/i);
    expect(alert.textContent).not.toMatch(/PAYMENT_INVALID|400/);
  });

  it.each([
    ["an unknown plan", { status: 422, code: "VALIDATION_ERROR", message: "That option is not available." }],
    ["a server problem", { status: 500, code: "INTERNAL_ERROR", message: "boom" }],
  ])("shows a calm sentence, never a code, for %s", async (_name, error) => {
    mocks.createCreditOrder.mockRejectedValue(error);
    await open();
    await buy("Single");
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toMatch(/did not go through/i);
    expect(alert.textContent).not.toMatch(/VALIDATION_ERROR|INTERNAL_ERROR|422|500|boom/);
  });

  it("says buying is unavailable (calmly) when the server answers 503", async () => {
    mocks.createCreditOrder.mockRejectedValue({ status: 503, code: "PAYMENTS_UNAVAILABLE", message: "Payments are not available right now." });
    await open();
    await buy("Single");
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toMatch(/not available right now/i);
    expect(alert.textContent).not.toMatch(/PAYMENTS_UNAVAILABLE|503/);
  });

  it("says plainly that this currency is not available when the payment provider refuses it (no provider names)", async () => {
    const user = userEvent.setup();
    mocks.createCreditOrder.mockRejectedValue({ status: 503, code: "PAYMENTS_CURRENCY_UNAVAILABLE", message: "Payments in this currency are not available right now." });
    await open();
    await user.click(screen.getByRole("button", { name: "Change currency" })); // dollars
    await user.click(await screen.findByRole("button", { name: "Buy Single" }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe("Payments in this currency are not available right now.");
    expect(alert.textContent).not.toMatch(/PAYMENTS_|503|razorpay|international/i);
    expect(mocks.createCreditOrder).toHaveBeenCalledWith("pack_1", "USD");
    // rupees still work: switching back is possible and the buttons are usable again
    await user.click(screen.getByRole("button", { name: "Change currency" }));
    expect((screen.getByRole("button", { name: "Buy Single" }) as HTMLButtonElement).disabled).toBe(false);
  });

  it.each([
    ["the server says buying is off", { ...summary, canBuy: false }],
    ["no plans are on sale", { ...summary, packs: [] }],
  ])("does not let anyone buy when %s", async (_name, data) => {
    mocks.getCredits.mockResolvedValue(data);
    render(<BuyCreditsDialog />);
    await act(async () => openBuyCredits());
    await screen.findByRole("dialog");
    expect((await screen.findByRole("alert")).textContent).toMatch(/not available right now/i);
    for (const b of screen.queryAllByRole("button", { name: /^Buy / })) expect((b as HTMLButtonElement).disabled).toBe(true);
  });
});

describe("running out of reports", () => {
  it("is recognised from the server's error code", () => {
    expect(isOutOfCredits({ code: "INSUFFICIENT_CREDITS", status: 402 })).toBe(true);
    expect(isOutOfCredits({ code: "CONFLICT" })).toBe(false);
    expect(isOutOfCredits(null)).toBe(false);
  });

  it("opens the plans window on the website", async () => {
    render(<BuyCreditsDialog />);
    await act(async () => {
      expect(afterStart({ code: "INSUFFICIENT_CREDITS", status: 402 })).toBe(true);
    });
    expect(await screen.findByRole("dialog")).toBeTruthy();
  });
});
