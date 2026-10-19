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

describe("credits over HTTP", () => {
  it("reads the balance, the price and whether buying is available", async () => {
    const { api } = setup(() =>
      json(200, { balance: 1, price_inr: 50, max_per_order: 20, can_buy: true, recent: [{ delta: 1, reason: "signup", created_at: "2026-10-19T10:00:00Z" }] }),
    );
    expect(await api.getCredits()).toEqual({
      balance: 1,
      priceInr: 50,
      maxPerOrder: 20,
      canBuy: true,
      recent: [{ delta: 1, reason: "signup", createdAt: "2026-10-19T10:00:00Z" }],
    });
  });

  it("rejects a response with a key the contract does not have", async () => {
    const { api } = setup(() => json(200, { balance: 1, price_inr: 50, max_per_order: 20, can_buy: true, recent: [], secret: "x" }));
    await expect(api.getCredits()).rejects.toThrow();
  });

  it("creates an order for a quantity and sends the proof back in the server's names", async () => {
    const { api, calls } = setup((_m, path) =>
      path === "/credits/orders"
        ? json(201, { order_id: "order_A1", key_id: "rzp_live_x", amount_paise: 15000, currency: "INR", quantity: 3 })
        : json(200, { balance: 4, added: 3 }),
    );
    const order = await api.createCreditOrder(3);
    expect(order).toEqual({ orderId: "order_A1", keyId: "rzp_live_x", amountPaise: 15000, currency: "INR", quantity: 3 });
    expect(calls[0]).toMatchObject({ method: "POST", path: "/credits/orders", body: { quantity: 3 } });
    const paid = await api.confirmCreditPayment({ razorpayOrderId: "order_A1", razorpayPaymentId: "pay_B2", razorpaySignature: "ab12" });
    expect(paid).toEqual({ balance: 4, added: 3 });
    expect(calls[1]).toMatchObject({
      path: "/credits/confirm",
      body: { razorpay_order_id: "order_A1", razorpay_payment_id: "pay_B2", razorpay_signature: "ab12" },
    });
  });
});
