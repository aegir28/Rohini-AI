// @vitest-environment jsdom
import { cleanup, render, renderHook, screen, within } from "@testing-library/react";
import { act } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const state = vi.hoisted(() => ({ data: undefined as unknown }));

vi.mock("@/features/credits/hooks", async () => {
  const actual = await vi.importActual<typeof import("@/features/credits/hooks")>("@/features/credits/hooks");
  return { ...actual, useCredits: () => ({ data: state.data, status: "success" }) };
});
vi.mock("@/features/family/language", () => ({ useUiLang: () => "en" }));

import { CreditsSheet } from "@/components/credits/credits-info-dialog";
import { CURRENCIES, useCurrency } from "@/features/credits/currency";
import { openBuyCredits } from "@/features/credits/hooks";

// The real catalogue the database holds: ₹99 for 1 report, ₹499 for 3, ₹1,399 for 10. A USD price is stored for each
// (the database requires one) but is never shown.
const PACKS = [
  { id: "pack_1", credits: 1, label: "Single", prices: { INR: 9900, USD: 119 } },
  { id: "pack_3", credits: 3, label: "Family", prices: { INR: 49900, USD: 599 } },
  { id: "pack_10", credits: 10, label: "Care", prices: { INR: 139900, USD: 1699 } },
];

/** A phone in New York, in English (US), that once picked dollars: everything that used to lead to dollars. */
beforeEach(() => {
  vi.spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions").mockReturnValue({ timeZone: "America/New_York" } as Intl.ResolvedDateTimeFormatOptions);
  vi.spyOn(window.navigator, "language", "get").mockReturnValue("en-US");
  vi.spyOn(window.navigator, "languages", "get").mockReturnValue(["en-US"]);
  window.localStorage.setItem("jenny:currency", "USD");
  state.data = { balance: 0, canBuy: true, packs: PACKS, recent: [] };
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  window.localStorage.clear();
});

describe("reports are sold in rupees only", () => {
  it("has a single sold currency: rupees", () => {
    expect(CURRENCIES).toEqual(["INR"]);
  });

  it("is rupees wherever the phone is and whatever was saved, and the switch does nothing", () => {
    const { result } = renderHook(() => useCurrency("en"));
    expect(result.current[0]).toBe("INR");
    act(() => result.current[1]());
    expect(result.current[0]).toBe("INR");
    expect(window.localStorage.getItem("jenny:currency")).toBe("USD"); // an old saved choice is ignored, not rewritten
  });

  it("still works with two currencies when asked to (the way back to dollars is one line)", () => {
    const { result } = renderHook(() => useCurrency("en", ["INR", "USD"]));
    expect(result.current[0]).toBe("USD"); // the saved choice
    act(() => result.current[1]());
    expect(result.current[0]).toBe("INR");
  });

  it("shows the three prices and the free report in rupees, with no dollars and no currency link", async () => {
    render(<CreditsSheet />);
    await act(async () => openBuyCredits());
    const sheetEl = await screen.findByTestId("credits-sheet");
    const sheet = within(sheetEl);
    for (const price of ["₹0", "₹99", "₹499", "₹1,399"]) expect(sheet.getByText(price)).toBeTruthy();
    for (const line of ["₹99 per report", "₹166 per report", "₹140 per report"]) expect(sheet.getByText(line)).toBeTruthy();
    expect(sheet.getByText("1 report")).toBeTruthy();
    expect(sheet.getByText("3 reports")).toBeTruthy();
    expect(sheet.getByText("10 reports")).toBeTruthy();
    expect(sheetEl.textContent).not.toMatch(/\$|USD|dollar/i);
    expect(sheet.queryByRole("button", { name: /currency/i })).toBeNull();
    // the middle plan, 3 reports, carries "Most popular"
    expect(within(sheet.getByTestId("plan-pack_3")).getByText("Most popular")).toBeTruthy();
  });
});
