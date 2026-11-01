import { afterEach, describe, expect, it, vi } from "vitest";
import { chooseProvider } from "@/features/credits/payment-provider";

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
    expect(await provider.purchase({ packId: "pack_1", currency: "INR" })).toEqual({ status: "unavailable" });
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
