// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { formatMoney, guessCurrency, perReport } from "@/features/credits/currency";

afterEach(() => vi.restoreAllMocks());

describe("showing an exact price", () => {
  it.each([
    [0, "INR", "₹0"],
    [9900, "INR", "₹99"],
    [44900, "INR", "₹449"],
    [149900, "INR", "₹1,499"],
    [4950, "INR", "₹49.50"],
    [0, "USD", "$0"],
    [699, "USD", "$6.99"],
    [2499, "USD", "$24.99"],
    [7999, "USD", "$79.99"],
    [100000, "USD", "$1,000.00"],
  ] as const)("%i in %s is %s", (minor, currency, shown) => {
    expect(formatMoney(minor, currency)).toBe(shown);
  });

  it("shows the price of one report in a plan", () => {
    expect(perReport(44900, 5, "INR")).toBe("₹90"); // 89.80 rounds to whole rupees
    expect(perReport(149900, 20, "INR")).toBe("₹75"); // 74.95
    expect(perReport(2499, 5, "USD")).toBe("$5.00"); // 4.998
    expect(perReport(7999, 20, "USD")).toBe("$4.00"); // 3.9995
  });
});

describe("which currency a first visit sees", () => {
  const zone = (timeZone: string) =>
    vi.spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions").mockReturnValue({ timeZone } as Intl.ResolvedDateTimeFormatOptions);

  it("is rupees in India (either spelling of the Kolkata time zone)", () => {
    zone("Asia/Kolkata");
    expect(guessCurrency("en")).toBe("INR");
    vi.restoreAllMocks();
    zone("Asia/Calcutta");
    expect(guessCurrency("en")).toBe("INR");
  });

  it("is rupees for a Hindi screen language, wherever the phone is", () => {
    zone("Europe/London");
    expect(guessCurrency("hi")).toBe("INR");
    expect(guessCurrency("hinglish")).toBe("INR");
  });

  it("is rupees for an Indian browser region, and dollars everywhere else", () => {
    zone("Europe/London");
    vi.spyOn(window.navigator, "language", "get").mockReturnValue("en-IN");
    vi.spyOn(window.navigator, "languages", "get").mockReturnValue(["en-IN"]);
    expect(guessCurrency("en")).toBe("INR");
    vi.spyOn(window.navigator, "language", "get").mockReturnValue("en-US");
    vi.spyOn(window.navigator, "languages", "get").mockReturnValue(["en-US"]);
    expect(guessCurrency("en")).toBe("USD");
  });
});
