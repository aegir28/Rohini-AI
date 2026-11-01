/**
 * How credits are paid for. Screens talk to this interface only, so a store billing provider (Google Play Billing) can be
 * added later by writing one more provider and choosing it in `chooseProvider`, without touching any screen.
 *
 * The phone app has no provider that takes money: `noPurchase` is used there and the Razorpay module is never loaded
 * (the dynamic import below sits in a branch the app build removes). Credits show as "Included" or "Coming soon".
 */
export type PurchaseResult =
  | { status: "paid"; added: number }
  | { status: "currency_unavailable" } // the payment provider cannot take this currency right now
  | { status: "closed" } // the person closed the provider's window without paying
  | { status: "failed" }
  | { status: "pending" } // paid, but not confirmed yet; the provider's own notice may still add the credits
  | { status: "unavailable" };

import type { Currency } from "./currency";

export interface PurchaseRequest {
  /** One of the packs the server lists (its price is set on the server, never here). */
  packId: string;
  /** The currency the person chose; the plan's own fixed price in it is charged. */
  currency: Currency;
  email?: string;
  /** Called with true when the provider opens its own window (hide ours), false when it closes. */
  onExternalWindow?: (open: boolean) => void;
}

export interface PaymentProvider {
  readonly id: "none" | "razorpay" | "google-play";
  /** False: no screen may offer buying. */
  readonly canPurchase: boolean;
  purchase(request: PurchaseRequest): Promise<PurchaseResult>;
}

export const noPurchase: PaymentProvider = {
  id: "none",
  canPurchase: false,
  async purchase() {
    return { status: "unavailable" };
  },
};

/** The provider for this build. The app never gets a money-taking provider until Play Billing is implemented. */
export async function chooseProvider(): Promise<PaymentProvider> {
  // The literal comparisons are what let the app build drop the import below (a shared constant is not folded).
  // NEXT_PUBLIC_BUY_CREDITS=false turns buying off in any build (the same switch app-shell uses to show the info sheet).
  if (process.env.NEXT_PUBLIC_TARGET === "app") return noPurchase;
  if (process.env.NEXT_PUBLIC_BUY_CREDITS === "false") return noPurchase;
  return (await import("./razorpay-provider")).razorpayProvider;
}
