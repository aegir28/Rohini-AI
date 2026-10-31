import { afterEach, describe, expect, it, vi } from "vitest";
import { chooseProvider } from "@/features/credits/payment-provider";
import { rupees } from "@/features/credits/money";

afterEach(() => vi.unstubAllEnvs());

describe("which payment provider a build uses", () => {
  it("is Razorpay on the website by default", async () => {
    expect((await chooseProvider()).id).toBe("razorpay");
  });

  it("is nothing in the app build, whatever else is set", async () => {
    vi.stubEnv("NEXT_PUBLIC_TARGET", "app");
    vi.stubEnv("NEXT_PUBLIC_BUY_CREDITS", "true");
    const provider = await chooseProvider();
    expect(provider.id).toBe("none");
    expect(provider.canPurchase).toBe(false);
    expect(await provider.purchase({ packId: "pack_1" })).toEqual({ status: "unavailable" });
  });

  it("is nothing in any build made with NEXT_PUBLIC_BUY_CREDITS=false", async () => {
    vi.stubEnv("NEXT_PUBLIC_BUY_CREDITS", "false");
    expect((await chooseProvider()).canPurchase).toBe(false);
  });

  it("ignores other values of the flag", async () => {
    vi.stubEnv("NEXT_PUBLIC_BUY_CREDITS", "0");
    expect((await chooseProvider()).canPurchase).toBe(true);
  });
});

describe("rupees from paise", () => {
  it.each([
    [5000, "50"],
    [22500, "225"],
    [4950, "49.50"],
    [100000, "1,000"],
  ])("%i paise is %s", (paise, shown) => {
    expect(rupees(paise)).toBe(shown);
  });
});
