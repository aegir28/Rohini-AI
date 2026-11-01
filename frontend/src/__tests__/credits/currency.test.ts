// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { formatMoney, guessCurrency, perReport } from "@/features/credits/currency";

afterEach(() => vi.restoreAllMocks());

describe("showing an exact price", () => {
  it.each([
    [0, "INR", "₹0"],
    [19900, "INR", "₹199"],
    [79900, "INR", "₹799"],
    [249900, "INR", "₹2,499"],
    [4950, "INR", "₹49.50"],
    [0, "USD", "$0"],
    [199, "USD", "$1.99"],
    [799, "USD", "$7.99"],
    [2499, "USD", "$24.99"],
    [100000, "USD", "$1,000.00"],
  ] as const)("%i in %s is %s", (minor, currency, shown) => {
    expect(formatMoney(minor, currency)).toBe(shown);
  });

  it("shows the price of one report in a plan", () => {
    expect(perReport(19900, 1, "INR")).toBe("₹199"); // one report: the plan price
    expect(perReport(199, 1, "USD")).toBe("$1.99");
    expect(perReport(79900, 5, "INR")).toBe("₹160"); // 159.80 rounds to whole rupees
    expect(perReport(249900, 20, "INR")).toBe("₹125"); // 124.95
    expect(perReport(799, 5, "USD")).toBe("$1.60"); // 159.8 cents
    expect(perReport(2499, 20, "USD")).toBe("$1.25"); // 124.95 cents rounds up, never to $1.24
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
