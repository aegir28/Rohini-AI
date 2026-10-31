import { afterEach, describe, expect, it, vi } from "vitest";
import { buyCreditsEnabled } from "@/features/credits/buy-flag";
import { rupees } from "@/features/credits/money";

afterEach(() => vi.unstubAllEnvs());

describe("the build switch for buying credits", () => {
  it("is on by default for the website", () => {
    expect(buyCreditsEnabled()).toBe(true);
  });

  it("is off in the app build, whatever else is set", () => {
    vi.stubEnv("NEXT_PUBLIC_TARGET", "app");
    expect(buyCreditsEnabled()).toBe(false);
    vi.stubEnv("NEXT_PUBLIC_BUY_CREDITS", "true");
    expect(buyCreditsEnabled()).toBe(false); // the Play rules win: the flag cannot turn buying on in the app
  });

  it("can be turned off in any build with NEXT_PUBLIC_BUY_CREDITS=false", () => {
    vi.stubEnv("NEXT_PUBLIC_BUY_CREDITS", "false");
    expect(buyCreditsEnabled()).toBe(false);
  });

  it("ignores other values", () => {
    vi.stubEnv("NEXT_PUBLIC_BUY_CREDITS", "0");
    expect(buyCreditsEnabled()).toBe(true);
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
