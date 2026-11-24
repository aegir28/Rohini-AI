/**
 * The phone app's way to talk to Google Play Billing. The Android shell (PlayBilling.java, exposed to the page as
 * `window.RohiniBilling`) does the buying; this file only sends it requests and waits for its answers. Nothing here
 * decides whether a report is added: only the server does, after asking Google (see google-play-provider.ts).
 *
 * Each request has an id; the shell answers by calling `window.__rohiniBillingReply(id, json)`. The shell is present only
 * in the Android app, so everywhere else `available()` is false and nothing is sent.
 */
export interface PlayProductInfo {
  productId: string;
  /** The price exactly as Google Play formats it for this person's country ("₹199.00"). Never computed here. */
  price: string;
}

export type BuyOutcome =
  | { status: "purchased"; productId: string; token: string }
  | { status: "cancelled" }
  | { status: "pending" } // Google is still taking the payment (for example, cash or a bank approval)
  | { status: "already_owned" } // an earlier purchase was never finished; restore finishes it
  | { status: "unavailable" } // Play Billing is not usable here (no Play Store, wrong account, product not set up)
  | { status: "error" };

export interface UnconsumedPurchase {
  productId: string;
  token: string;
}

interface NativeBilling {
  request(id: string, method: string, argsJson: string): void;
}
interface BillingWindow {
  RohiniBilling?: NativeBilling;
  __rohiniBillingReply?: (id: string, json: string) => void;
}

const waiting = new Map<string, (value: unknown) => void>();
let counter = 0;

function native(): NativeBilling | undefined {
  return typeof window === "undefined" ? undefined : (window as unknown as BillingWindow).RohiniBilling;
}

function install(): void {
  const w = window as unknown as BillingWindow;
  w.__rohiniBillingReply = (id, json) => {
    const done = waiting.get(id);
    if (!done) return;
    waiting.delete(id);
    try {
      done(JSON.parse(json));
    } catch {
      done(undefined);
    }
  };
}

/** Sends one request; resolves with the parsed answer, or undefined if the shell is missing, slow or answers badly. */
function ask(method: string, args: Record<string, unknown>, timeoutMs: number | null): Promise<unknown> {
  const shell = native();
  if (!shell) return Promise.resolve(undefined);
  install();
  return new Promise((resolve) => {
    const id = `b${++counter}`;
    const timer = timeoutMs === null ? undefined : setTimeout(() => {
      waiting.delete(id);
      resolve(undefined);
    }, timeoutMs);
    waiting.set(id, (value) => {
      if (timer) clearTimeout(timer);
      resolve(value);
    });
    try {
      shell.request(id, method, JSON.stringify(args));
    } catch {
      waiting.delete(id);
      if (timer) clearTimeout(timer);
      resolve(undefined);
    }
  });
}

const isObject = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null;

export const playBilling = {
  /** True only inside the Android app that carries the billing shell. */
  available(): boolean {
    return native() !== undefined;
  },

  /** Google Play's own details (price text) for these products. Products Play does not know are left out. */
  async products(productIds: string[]): Promise<PlayProductInfo[]> {
    const answer = await ask("products", { productIds }, 20_000);
    if (!isObject(answer) || !Array.isArray(answer.products)) return [];
    return answer.products.flatMap((p: unknown) =>
      isObject(p) && typeof p.productId === "string" && typeof p.price === "string" ? [{ productId: p.productId, price: p.price }] : [],
    );
  },

  /** Opens Google's payment screen. `accountId` is the obfuscated account id the server gave us (a hash of the user id). */
  async buy(productId: string, accountId: string): Promise<BuyOutcome> {
    const answer = await ask("buy", { productId, accountId }, null); // the person takes as long as they need
    if (!isObject(answer)) return { status: "error" };
    switch (answer.status) {
      case "purchased":
        return typeof answer.productId === "string" && typeof answer.token === "string"
          ? { status: "purchased", productId: answer.productId, token: answer.token }
          : { status: "error" };
      case "cancelled":
      case "pending":
      case "already_owned":
      case "unavailable":
        return { status: answer.status };
      default:
        return { status: "error" };
    }
  },

  /** Purchases Google still holds as unconsumed (paid for, but the app never finished them). */
  async unconsumed(): Promise<UnconsumedPurchase[]> {
    const answer = await ask("unconsumed", {}, 20_000);
    if (!isObject(answer) || !Array.isArray(answer.purchases)) return [];
    return answer.purchases.flatMap((p: unknown) =>
      isObject(p) && typeof p.productId === "string" && typeof p.token === "string" ? [{ productId: p.productId, token: p.token }] : [],
    );
  },

  /**
   * Google Play's own details (price text) for one SUBSCRIPTION product. The Android shell must implement the
   * "subscriptionProducts", "buySubscription" and "subscriptions" requests (company/engineering/clinic-billing.md); a shell
   * that does not answers "error", which reads as "not available here" and the screen falls back to its other ways to pay.
   */
  async subscriptionProduct(productId: string): Promise<PlayProductInfo | null> {
    const answer = await ask("subscriptionProducts", { productIds: [productId] }, 20_000);
    if (!isObject(answer) || !Array.isArray(answer.products)) return null;
    const found = answer.products.find((p: unknown) => isObject(p) && p.productId === productId && typeof p.price === "string");
    return isObject(found) ? { productId, price: String(found.price) } : null;
  },

  /** Opens Google's subscribe screen. `accountId` is the clinic's obfuscated account id the server gave us. */
  async subscribe(productId: string, accountId: string): Promise<BuyOutcome> {
    const answer = await ask("buySubscription", { productId, accountId }, null);
    if (!isObject(answer)) return { status: "error" };
    switch (answer.status) {
      case "purchased":
        return typeof answer.productId === "string" && typeof answer.token === "string"
          ? { status: "purchased", productId: answer.productId, token: answer.token }
          : { status: "error" };
      case "cancelled":
      case "pending":
      case "already_owned":
      case "unavailable":
        return { status: answer.status };
      default:
        return { status: "error" };
    }
  },

  /** Subscription purchases Google holds for this Google account (so a purchase made while the app was closed is reported). */
  async subscriptions(): Promise<UnconsumedPurchase[]> {
    const answer = await ask("subscriptions", {}, 20_000);
    if (!isObject(answer) || !Array.isArray(answer.purchases)) return [];
    return answer.purchases.flatMap((p: unknown) =>
      isObject(p) && typeof p.productId === "string" && typeof p.token === "string" ? [{ productId: p.productId, token: p.token }] : [],
    );
  },

  /** Tells Google the purchase is finished so it can be bought again. Called only after the server confirmed it. */
  async consume(token: string): Promise<boolean> {
    const answer = await ask("consume", { token }, 20_000);
    return isObject(answer) && answer.ok === true;
  },
};
