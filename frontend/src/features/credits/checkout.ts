import type { CreditOrder, CreditPaymentProof } from "@/domain/types";

const SCRIPT = "https://checkout.razorpay.com/v1/checkout.js";

interface RazorpayResponse {
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
}
interface RazorpayWindow {
  Razorpay?: new (options: Record<string, unknown>) => { open(): void; on(event: string, handler: () => void): void };
}

/** Loads Razorpay's payment window script once. Rejects when it cannot be loaded (offline, blocked). */
export function loadCheckout(): Promise<void> {
  const w = window as unknown as RazorpayWindow;
  if (w.Razorpay) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>(`script[src="${SCRIPT}"]`);
    const script = existing ?? document.createElement("script");
    script.addEventListener("load", () => resolve(), { once: true });
    script.addEventListener("error", () => reject(new Error("checkout")), { once: true });
    if (!existing) {
      script.src = SCRIPT;
      script.async = true;
      document.head.appendChild(script);
    }
  });
}

export type CheckoutOutcome = { status: "paid"; proof: CreditPaymentProof } | { status: "closed" } | { status: "failed" };

/**
 * Opens the payment window for an order the server created. Resolves when the person has paid (with the proof the
 * server verifies), closed the window, or the payment failed. Nothing here decides whether credits are added: only the
 * server does, after checking the proof.
 */
export async function openCheckout(order: CreditOrder, prefill: { email?: string }): Promise<CheckoutOutcome> {
  await loadCheckout();
  const Razorpay = (window as unknown as RazorpayWindow).Razorpay;
  if (!Razorpay) return { status: "failed" };
  return new Promise((resolve) => {
    const checkout = new Razorpay({
      key: order.keyId,
      order_id: order.orderId,
      amount: order.amountPaise,
      currency: order.currency,
      name: "Agent Jenny",
      description: order.quantity === 1 ? "1 credit" : `${order.quantity} credits`,
      prefill: prefill.email ? { email: prefill.email } : undefined,
      theme: { color: "#14171c" },
      handler: (r: RazorpayResponse) =>
        resolve({
          status: "paid",
          proof: { razorpayOrderId: r.razorpay_order_id, razorpayPaymentId: r.razorpay_payment_id, razorpaySignature: r.razorpay_signature },
        }),
      modal: { ondismiss: () => resolve({ status: "closed" }) },
    });
    checkout.on("payment.failed", () => resolve({ status: "failed" }));
    checkout.open();
  });
}
