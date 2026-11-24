// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { act } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const hoisted = vi.hoisted(() => ({
  data: undefined as unknown,
  confirm: vi.fn(),
  lang: "en" as "en" | "hi",
}));

vi.mock("@/lib/api", () => ({ api: { confirmPlayPurchase: hoisted.confirm } }));
vi.mock("@/features/credits/hooks", async () => {
  const actual = await vi.importActual<typeof import("@/features/credits/hooks")>("@/features/credits/hooks");
  return { ...actual, useCredits: () => ({ data: hoisted.data, status: "success" }) };
});
vi.mock("@/features/family/language", () => ({ useUiLang: () => hoisted.lang }));

import { CreditsSheet } from "@/components/credits/credits-info-dialog";
import { PlayPlans } from "@/components/credits/play-plans";
import { playBilling } from "@/features/credits/google-play-bridge";
import { googlePlayProvider, reportPurchase, restorePlayPurchases } from "@/features/credits/google-play-provider";
import { openBuyCredits } from "@/features/credits/hooks";
import { chooseProvider } from "@/features/credits/payment-provider";

const PACKS = [
  { id: "pack_1", credits: 1, label: "Single", prices: { INR: 9900, USD: 119 } },
  { id: "pack_3", credits: 3, label: "Family", prices: { INR: 49900, USD: 599 } },
  { id: "pack_10", credits: 10, label: "Care", prices: { INR: 139900, USD: 1699 } },
];
const PLAY = {
  accountId: "a".repeat(64),
  products: [
    { packId: "pack_1", productId: "rohini_single", credits: 1 },
    { packId: "pack_3", productId: "rohini_family", credits: 5 },
    { packId: "pack_10", productId: "rohini_care", credits: 20 },
  ],
};
const PLAY_PRICES = { rohini_single: "₹189.00", rohini_family: "₹759.00", rohini_care: "₹2,399.00" }; // deliberately not the website's

type Call = { method: string; args: Record<string, unknown> };
/** A pretend Android shell: records each request and answers it the way PlayBilling.java does. */
function installShell(answers: Record<string, unknown>) {
  const calls: Call[] = [];
  (window as unknown as Record<string, unknown>).RohiniBilling = {
    request(id: string, method: string, argsJson: string) {
      calls.push({ method, args: JSON.parse(argsJson) });
      const answer = typeof answers[method] === "function" ? (answers[method] as (a: unknown) => unknown)(JSON.parse(argsJson)) : answers[method];
      setTimeout(() => (window as unknown as { __rohiniBillingReply: (i: string, j: string) => void }).__rohiniBillingReply(id, JSON.stringify(answer)), 0);
    },
  };
  return calls;
}

beforeEach(() => {
  hoisted.lang = "en";
  hoisted.data = { balance: 0, canBuy: false, packs: PACKS, recent: [], play: PLAY };
  hoisted.confirm.mockReset();
});
afterEach(() => {
  cleanup();
  delete (window as unknown as Record<string, unknown>).RohiniBilling;
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
});

const shellProducts = { products: Object.entries(PLAY_PRICES).map(([productId, price]) => ({ productId, price })) };

describe("the bridge to the Android shell", () => {
  it("does nothing and finds nothing when there is no shell (the website, a browser)", async () => {
    expect(playBilling.available()).toBe(false);
    expect(await playBilling.products(["rohini_single"])).toEqual([]);
    expect(await playBilling.buy("rohini_single", "x")).toEqual({ status: "error" });
    expect(await playBilling.unconsumed()).toEqual([]);
    expect(await playBilling.consume("t")).toBe(false);
  });

  it("returns Google's price text untouched and drops malformed rows", async () => {
    installShell({ products: { products: [{ productId: "rohini_single", price: "₹189.00" }, { productId: 5 }, "x"] } });
    expect(await playBilling.products(["rohini_single"])).toEqual([{ productId: "rohini_single", price: "₹189.00" }]);
  });

  it("treats an answer it does not understand as an error, never as a purchase", async () => {
    installShell({ buy: { status: "purchased" } }); // no token
    expect(await playBilling.buy("rohini_single", "x")).toEqual({ status: "error" });
    installShell({ buy: { status: "weird" } });
    expect(await playBilling.buy("rohini_single", "x")).toEqual({ status: "error" });
  });
});

describe("reporting a purchase to the server", () => {
  it("adds nothing itself, and finishes the purchase with Google only when the server could not", async () => {
    const calls = installShell({ consume: { ok: true } });
    hoisted.confirm.mockResolvedValue({ status: "credited", balance: 6, added: 5, consumed: true });
    expect(await reportPurchase("rohini_family", "tok")).toEqual({ status: "paid", added: 5 });
    expect(calls).toEqual([]); // the server already consumed it
    hoisted.confirm.mockResolvedValue({ status: "credited", balance: 6, added: 5, consumed: false });
    await reportPurchase("rohini_family", "tok");
    expect(calls).toEqual([{ method: "consume", args: { token: "tok" } }]);
  });

  it("does not consume a purchase the server did not accept (pending, cancelled, refused, network down)", async () => {
    const calls = installShell({ consume: { ok: true } });
    hoisted.confirm.mockResolvedValueOnce({ status: "pending", balance: 0, added: 0, consumed: false });
    expect(await reportPurchase("rohini_family", "tok")).toEqual({ status: "pending" });
    hoisted.confirm.mockResolvedValueOnce({ status: "cancelled", balance: 0, added: 0, consumed: false });
    expect(await reportPurchase("rohini_family", "tok")).toEqual({ status: "closed" });
    hoisted.confirm.mockRejectedValueOnce(Object.assign(new Error("x"), { code: "PAYMENT_INVALID" }));
    expect(await reportPurchase("rohini_family", "tok")).toEqual({ status: "failed" });
    hoisted.confirm.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    expect(await reportPurchase("rohini_family", "tok")).toEqual({ status: "pending" }); // kept safe, retried at the next start
    hoisted.confirm.mockRejectedValueOnce(Object.assign(new Error("x"), { status: 503 }));
    expect(await reportPurchase("rohini_family", "tok")).toEqual({ status: "unavailable" });
    expect(calls).toEqual([]);
  });

  it("on start sends every purchase Google still holds, one by one", async () => {
    installShell({ unconsumed: { purchases: [{ productId: "rohini_single", token: "t1" }, { productId: "rohini_care", token: "t2" }] }, consume: { ok: true } });
    hoisted.confirm
      .mockResolvedValueOnce({ status: "credited", balance: 2, added: 1, consumed: true })
      .mockRejectedValueOnce(new TypeError("offline"));
    expect(await restorePlayPurchases()).toBe(1);
    expect(hoisted.confirm.mock.calls).toEqual([["rohini_single", "t1"], ["rohini_care", "t2"]]);
  });

  it("restores nothing and asks nothing outside the Android app", async () => {
    expect(await restorePlayPurchases()).toBe(0);
    expect(hoisted.confirm).not.toHaveBeenCalled();
  });
});

describe("buying with Google Play", () => {
  const request = { packId: "", currency: "INR" as const, playProductId: "rohini_family", playAccountId: PLAY.accountId };

  it("opens Google's payment screen with the product and the obfuscated account id, then reports the token", async () => {
    const calls = installShell({ buy: { status: "purchased", productId: "rohini_family", token: "tok" }, consume: { ok: true } });
    hoisted.confirm.mockResolvedValue({ status: "credited", balance: 6, added: 5, consumed: true });
    expect(await googlePlayProvider.purchase(request)).toEqual({ status: "paid", added: 5 });
    expect(calls[0]).toEqual({ method: "buy", args: { productId: "rohini_family", accountId: PLAY.accountId } });
    expect(hoisted.confirm).toHaveBeenCalledWith("rohini_family", "tok");
  });

  it.each([
    [{ status: "cancelled" }, { status: "closed" }],
    [{ status: "pending" }, { status: "pending" }],
    [{ status: "unavailable" }, { status: "unavailable" }],
    [{ status: "error" }, { status: "failed" }],
  ])("maps Google's %o to %o and tells the server nothing", async (shell, expected) => {
    installShell({ buy: shell });
    expect(await googlePlayProvider.purchase(request)).toEqual(expected);
    expect(hoisted.confirm).not.toHaveBeenCalled();
  });

  it("an already-owned product is finished by the restore instead of being bought twice", async () => {
    installShell({ buy: { status: "already_owned" }, unconsumed: { purchases: [{ productId: "rohini_family", token: "old" }] } });
    hoisted.confirm.mockResolvedValue({ status: "credited", balance: 6, added: 5, consumed: true });
    expect(await googlePlayProvider.purchase(request)).toEqual({ status: "paid", added: 5 });
    expect(hoisted.confirm).toHaveBeenCalledWith("rohini_family", "old");
  });

  it("refuses to start without a product, an account id or the Android shell", async () => {
    installShell({ buy: { status: "purchased", productId: "x", token: "t" } });
    expect(await googlePlayProvider.purchase({ packId: "", currency: "INR" })).toEqual({ status: "unavailable" });
    delete (window as unknown as Record<string, unknown>).RohiniBilling;
    expect(await googlePlayProvider.purchase(request)).toEqual({ status: "unavailable" });
  });
});

describe("which provider each build uses", () => {
  it("the app with the billing flag uses Google Play; without it, nothing; the website keeps Razorpay", async () => {
    vi.stubEnv("NEXT_PUBLIC_TARGET", "app");
    vi.stubEnv("NEXT_PUBLIC_GOOGLE_BILLING", "1");
    expect((await chooseProvider()).id).toBe("google-play");
    vi.stubEnv("NEXT_PUBLIC_GOOGLE_BILLING", "");
    expect((await chooseProvider()).id).toBe("none");
    vi.unstubAllEnvs();
    expect((await chooseProvider()).id).toBe("razorpay");
    vi.stubEnv("NEXT_PUBLIC_GOOGLE_BILLING", "1"); // the flag alone never gives the website Google Play
    expect((await chooseProvider()).id).toBe("razorpay");
  });

  it("the Google Play files never mention Razorpay, and the app never imports the Razorpay files", () => {
    const read = (p: string) => readFileSync(join(process.cwd(), "src", p), "utf8");
    for (const file of ["features/credits/google-play-bridge.ts", "features/credits/google-play-provider.ts", "components/credits/play-plans.tsx", "i18n/credits-play-text.ts"]) {
      expect(read(file)).not.toMatch(/razorpay|checkout\.js/i);
    }
    const sheet = read("components/credits/credits-info-dialog.tsx");
    expect(sheet).not.toMatch(/razorpay|buy-credits-dialog/i);
  });
});

describe("the plans in the app", () => {
  it("show Google Play's own prices, the report counts and Most popular on Family, in English", async () => {
    installShell({ products: shellProducts });
    render(<PlayPlans lang="en" />);
    const plans = within(await screen.findByTestId("play-plans"));
    for (const price of Object.values(PLAY_PRICES)) expect(plans.getByText(price)).toBeTruthy();
    expect(plans.getAllByRole("article")).toHaveLength(3);
    expect(plans.getByText("1 report")).toBeTruthy();
    expect(plans.getByText("5 reports")).toBeTruthy();
    expect(plans.getByText("20 reports")).toBeTruthy();
    expect(plans.getAllByText("Most popular")).toHaveLength(1);
    expect(within(screen.getByTestId("play-plan-pack_3")).getByText("Most popular")).toBeTruthy();
    const text = screen.getByTestId("play-plans").textContent ?? "";
    expect(text).not.toMatch(/credit|razorpay|upi|netbanking/i);
    expect(text).not.toMatch(/₹99|₹499|₹1,399|\$/); // nothing from the website's price list
  });

  it("speak Hindi", async () => {
    installShell({ products: shellProducts });
    render(<PlayPlans lang="hi" />);
    const plans = within(await screen.findByTestId("play-plans"));
    expect(plans.getByText("सबसे लोकप्रिय")).toBeTruthy();
    expect(plans.getAllByRole("button", { name: /खरीदें/ })).toHaveLength(3);
    expect(plans.getByText("5 रिपोर्ट")).toBeTruthy();
    expect(screen.getByTestId("play-plans").textContent).not.toMatch(/credit/i);
  });

  it("show no price and no Buy button when Google Play does not know the products", async () => {
    installShell({ products: { products: [] } });
    render(<PlayPlans lang="en" />);
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.queryAllByRole("button")).toHaveLength(0);
  });

  it("show nothing at all when the server has Google Play off", async () => {
    hoisted.data = { balance: 0, canBuy: true, packs: PACKS, recent: [] };
    installShell({ products: shellProducts });
    const { container } = render(<PlayPlans lang="en" />);
    expect(container.innerHTML).toBe("");
  });

  it("buy opens Google Play and then say calmly what happened", async () => {
    installShell({ products: shellProducts, buy: { status: "purchased", productId: "rohini_family", token: "tok" }, consume: { ok: true } });
    hoisted.confirm.mockResolvedValue({ status: "credited", balance: 6, added: 5, consumed: true });
    render(<PlayPlans lang="en" />);
    await userEvent.click(await screen.findByRole("button", { name: "Buy Family" }));
    expect(await screen.findByText("Done. 5 reports added.")).toBeTruthy();
  });

  it("a network error never shows a raw error, only that the payment is being confirmed", async () => {
    installShell({ products: shellProducts, buy: { status: "purchased", productId: "rohini_single", token: "tok" } });
    hoisted.confirm.mockRejectedValue(new TypeError("Failed to fetch"));
    render(<PlayPlans lang="en" />);
    await userEvent.click(await screen.findByRole("button", { name: "Buy Single" }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toMatch(/being confirmed/);
    expect(alert.textContent).not.toMatch(/fetch|TypeError|error/i);
  });
});

describe("the reports sheet in the app", () => {
  beforeEach(() => {
    vi.spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions").mockReturnValue({ timeZone: "Asia/Kolkata" } as Intl.ResolvedDateTimeFormatOptions);
    vi.stubEnv("NEXT_PUBLIC_TARGET", "app");
  });

  it("with the billing flag off shows no plan, price or Buy button even if the server sent Play products", async () => {
    render(<CreditsSheet />);
    await act(async () => openBuyCredits());
    const sheet = await screen.findByTestId("credits-sheet");
    expect(screen.queryByTestId("play-plans")).toBeNull();
    expect(sheet.textContent).not.toMatch(/[₹$]|per report|most popular/i);
    expect(within(sheet).queryAllByRole("button", { name: /buy/i })).toHaveLength(0);
  });

  it("with the billing flag on shows the Google Play plans", async () => {
    vi.stubEnv("NEXT_PUBLIC_GOOGLE_BILLING", "1");
    installShell({ products: shellProducts, unconsumed: { purchases: [] } });
    vi.resetModules();
    const { CreditsSheet: Sheet } = await import("@/components/credits/credits-info-dialog");
    const { openBuyCredits: open } = await import("@/features/credits/hooks");
    render(<Sheet />);
    await act(async () => open());
    await waitFor(() => expect(screen.getByTestId("play-plans")).toBeTruthy());
    expect(screen.getByText("₹759.00")).toBeTruthy();
  });
});
