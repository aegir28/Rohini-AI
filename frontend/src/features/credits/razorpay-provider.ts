import { api } from "@/lib/api";
import { invalidateQueries } from "@/lib/use-query";
import { openCheckout } from "./checkout";
import type { PaymentProvider } from "./payment-provider";

/** The website's way to pay (UPI, cards, netbanking). The server decides whether credits are added, never this code. */
export const razorpayProvider: PaymentProvider = {
  id: "razorpay",
  canPurchase: true,
  async purchase({ packId, currency, email, onExternalWindow }) {
    try {
      const order = await api.createCreditOrder(packId, currency);
      onExternalWindow?.(true);
      const outcome = await openCheckout(order, { email });
      onExternalWindow?.(false);
      if (outcome.status === "closed") return { status: "closed" };
      if (outcome.status === "failed") return { status: "failed" };
      try {
        const paid = await api.confirmCreditPayment(outcome.proof);
        return { status: "paid", added: paid.added || order.quantity };
      } catch {
        return { status: "pending" };
      } finally {
        invalidateQueries();
      }
    } catch (e) {
      onExternalWindow?.(false);
      const code = (e as { code?: string }).code;
      if (code === "PAYMENTS_CURRENCY_UNAVAILABLE") return { status: "currency_unavailable" };
      const unavailable = (e as { status?: number }).status === 503 || (e as Error).message === "PAYMENTS_UNAVAILABLE";
      return { status: unavailable ? "unavailable" : "failed" };
    }
  },
};
