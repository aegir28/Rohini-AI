import { describe, expect, it } from "vitest";
import { createHttpApi, createHttpClient } from "@/lib/api/http";
import { withValidation } from "@/lib/api/validate";

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

function setup(handler: (method: string, path: string, body: unknown) => Response) {
  const calls: { method: string; path: string; body?: unknown }[] = [];
  const client = createHttpClient({
    baseUrl: "http://api.test",
    newRequestId: () => "req_sent",
    fetchImpl: (async (url: string, init: RequestInit) => {
      const path = url.replace("http://api.test/api/v1", "");
      const body = init.body ? JSON.parse(String(init.body)) : undefined;
      calls.push({ method: init.method ?? "GET", path, body });
      return handler(init.method ?? "GET", path, body);
    }) as typeof fetch,
  });
  return { api: withValidation(createHttpApi(client)), calls };
}

const packs = [
  { id: "pack_1", credits: 1, label: "Single", prices: { INR: 19900, USD: 199 } },
  { id: "pack_5", credits: 5, label: "Family", prices: { INR: 79900, USD: 799 } },
];

describe("credits over HTTP", () => {
  it("reads the balance, the packs on sale and whether buying is available", async () => {
    const { api } = setup(() =>
      json(200, { balance: 1, can_buy: true, packs, recent: [{ delta: 1, reason: "signup", created_at: "2026-10-19T10:00:00Z" }] }),
    );
    expect(await api.getCredits()).toEqual({
      balance: 1,
      canBuy: true,
      packs: [
        { id: "pack_1", credits: 1, label: "Single", prices: { INR: 19900, USD: 199 } },
        { id: "pack_5", credits: 5, label: "Family", prices: { INR: 79900, USD: 799 } },
      ],
      recent: [{ delta: 1, reason: "signup", createdAt: "2026-10-19T10:00:00Z" }],
    });
  });

  it("reads a summary with buying off (no packs listed)", async () => {
    const { api } = setup(() => json(200, { balance: 0, can_buy: false, recent: [] }));
    expect(await api.getCredits()).toEqual({ balance: 0, canBuy: false, packs: [], recent: [] });
  });

  it("rejects a response with a key the contract does not have", async () => {
    const { api } = setup(() => json(200, { balance: 1, can_buy: true, packs, recent: [], secret: "x" }));
    await expect(api.getCredits()).rejects.toThrow();
  });

  it("rejects the old price fields and a pack with an unexpected key", async () => {
    const old = setup(() => json(200, { balance: 1, price_inr: 50, max_per_order: 20, can_buy: true, recent: [] }));
    await expect(old.api.getCredits()).rejects.toThrow();
    const odd = setup(() => json(200, { balance: 1, can_buy: true, packs: [{ ...packs[0], extra: 1 }], recent: [] }));
    await expect(odd.api.getCredits()).rejects.toThrow();
  });

  it("rejects a pack priced in only one currency or in a third one", async () => {
    const one = setup(() => json(200, { balance: 1, can_buy: true, packs: [{ ...packs[0], prices: { INR: 19900 } }], recent: [] }));
    await expect(one.api.getCredits()).rejects.toThrow();
    const three = setup(() => json(200, { balance: 1, can_buy: true, packs: [{ ...packs[0], prices: { INR: 19900, USD: 199, EUR: 600 } }], recent: [] }));
    await expect(three.api.getCredits()).rejects.toThrow();
  });

  it("never lets a negative balance through", async () => {
    const { api } = setup(() => json(200, { balance: -5, can_buy: true, packs, recent: [] }));
    await expect(api.getCredits()).rejects.toThrow();
  });

  it.each([
    ["INR", 79900],
    ["USD", 799],
  ] as const)("creates an order for a plan id and a currency (never an amount) in %s", async (currency, amount) => {
    const { api, calls } = setup((_m, path) =>
      path === "/credits/orders"
        ? json(201, { order_id: "order_A1", key_id: "rzp_test_x", amount_minor: amount, currency, quantity: 5 })
        : json(200, { balance: 6, added: 5 }),
    );
    const order = await api.createCreditOrder("pack_5", currency);
    expect(order).toEqual({ orderId: "order_A1", keyId: "rzp_test_x", amountMinor: amount, currency, quantity: 5 });
    expect(calls[0]).toMatchObject({ method: "POST", path: "/credits/orders", body: { pack_id: "pack_5", currency } });
    expect(Object.keys(calls[0].body as object).sort()).toEqual(["currency", "pack_id"]);
  });

  it("rejects an order in a currency the contract does not have", async () => {
    const { api } = setup(() => json(201, { order_id: "order_A1", key_id: "rzp_test_x", amount_minor: 600, currency: "EUR", quantity: 1 }));
    await expect(api.createCreditOrder("pack_1", "USD")).rejects.toThrow();
  });

  it("sends the payment proof back in the server's names", async () => {
    const { api, calls } = setup(() => json(200, { balance: 6, added: 5 }));
    const paid = await api.confirmCreditPayment({ razorpayOrderId: "order_A1", razorpayPaymentId: "pay_B2", razorpaySignature: "ab12" });
    expect(paid).toEqual({ balance: 6, added: 5 });
    expect(calls[0]).toMatchObject({
      path: "/credits/confirm",
      body: { razorpay_order_id: "order_A1", razorpay_payment_id: "pay_B2", razorpay_signature: "ab12" },
    });
  });
});
