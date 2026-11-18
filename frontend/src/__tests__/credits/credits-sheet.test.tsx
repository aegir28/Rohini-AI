// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen, within } from "@testing-library/react";
import { act } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const state = vi.hoisted(() => ({ data: undefined as unknown }));

vi.mock("@/features/credits/hooks", async () => {
  const actual = await vi.importActual<typeof import("@/features/credits/hooks")>("@/features/credits/hooks");
  return { ...actual, useCredits: () => ({ data: state.data, status: "success" }) };
});
vi.mock("@/features/family/language", () => ({ useUiLang: () => "en" }));

import { CreditsSheet } from "@/components/credits/credits-info-dialog";
import { openBuyCredits } from "@/features/credits/hooks";


// These tests cover switching currency, so they run with both currencies on sale (the app itself sells rupees only).
vi.mock("@/features/credits/currency", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/features/credits/currency")>()), CURRENCIES: ["INR", "USD"] }));

const PACKS = [
  { id: "pack_1", credits: 1, label: "Single", prices: { INR: 9900, USD: 119 } },
  { id: "pack_3", credits: 3, label: "Family", prices: { INR: 49900, USD: 599 } },
  { id: "pack_10", credits: 10, label: "Care", prices: { INR: 139900, USD: 1699 } },
];

beforeEach(() => {
  vi.spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions").mockReturnValue({ timeZone: "Asia/Kolkata" } as Intl.ResolvedDateTimeFormatOptions);
  try {
    window.localStorage.removeItem("jenny:currency");
  } catch {
    /* no storage here */
  }
  state.data = { balance: 0, canBuy: true, packs: PACKS, recent: [] };
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const open = async () => {
  render(<CreditsSheet />);
  await act(async () => openBuyCredits());
  return await screen.findByTestId("credits-sheet");
};

describe("the reports sheet when the plans are shown for information (a website build with buying off)", () => {
  it("shows the balance and the four plans with their prices", async () => {
    const sheet = within(await open());
    expect(sheet.getByText("No reports left")).toBeTruthy();
    expect(sheet.getAllByRole("article")).toHaveLength(4);
    for (const price of ["₹0", "₹99", "₹499", "₹1,399"]) expect(sheet.getByText(price)).toBeTruthy();
    expect(sheet.getByText("Most popular")).toBeTruthy();
  });

  it("has no Buy button, no payment text and no link that sends anyone to pay elsewhere", async () => {
    const sheetEl = await open();
    const sheet = within(sheetEl);
    expect(sheet.queryAllByRole("button", { name: /buy/i })).toHaveLength(0);
    expect(sheet.queryAllByRole("link")).toHaveLength(0);
    expect(sheetEl.querySelector("a[href]")).toBeNull();
    expect(sheetEl.textContent).not.toMatch(/(razorpay|upi|netbanking|checkout)|pay now|credit/i);
    // the only buttons are Change currency, the (disabled) Free "Included", the partner-code link, and the
    // two ways to close the sheet
    const names = sheet.getAllByRole("button").map((b) => b.textContent);
    expect(names.sort()).toEqual(["Change currency", "Close", "Close", "Have a partner code?", "Included"].sort());
  });

  it("lists what every plan includes, without the PDF line, and keeps the preparation-not-diagnosis line", async () => {
    const sheet = within(await open());
    expect(sheet.getByRole("heading", { name: "Included in every plan" })).toBeTruthy();
    expect(sheet.queryByText("Save your report as a PDF")).toBeNull();
    expect(sheet.getByText(/not a diagnosis/)).toBeTruthy();
    for (const line of ["₹99 per report", "₹166 per report", "₹140 per report"]) expect(sheet.getByText(line)).toBeTruthy();
  });

  it("shows the balance as a plain count when reports are left", async () => {
    state.data = { balance: 3, canBuy: true, packs: PACKS, recent: [] };
    expect(within(await open()).getByText("3 reports left")).toBeTruthy();
  });

  it("copes with no plans loaded yet", async () => {
    state.data = undefined;
    const sheet = within(await open());
    expect(sheet.queryAllByRole("article")).toHaveLength(0);
    expect(sheet.getAllByRole("button", { name: "Close" }).length).toBeGreaterThan(0);
  });
});

describe("the Android app build shows no price at all", () => {
  beforeEach(() => vi.stubEnv("NEXT_PUBLIC_TARGET", "app"));
  afterEach(() => vi.unstubAllEnvs());

  it("shows only the balance: no plan card, no price, no currency switch, no Buy button, no link", async () => {
    const sheetEl = await open();
    const sheet = within(sheetEl);
    expect(sheet.getByText("No reports left")).toBeTruthy();
    expect(sheet.queryAllByRole("article")).toHaveLength(0);
    expect(sheetEl.textContent).not.toMatch(/[₹$]|INR|USD|per report|most popular/i);
    expect(sheet.queryAllByRole("button", { name: /buy|currency/i })).toHaveLength(0);
    expect(sheet.queryAllByRole("link")).toHaveLength(0);
    expect(sheetEl.querySelector("a[href]")).toBeNull();
  });
});

describe("which screen each build mounts", () => {
  const shell = readFileSync(join(process.cwd(), "src/components/layout/app-shell.tsx"), "utf8");

  it("the app build and any build with the buy flag off mount the information sheet, not the buying window", () => {
    expect(shell).toMatch(/NEXT_PUBLIC_TARGET === "app" \|\| process\.env\.NEXT_PUBLIC_BUY_CREDITS === "false"\s*\n?\s*\? \(\) => null/);
    expect(shell).toMatch(/NEXT_PUBLIC_TARGET === "app" \|\| process\.env\.NEXT_PUBLIC_BUY_CREDITS === "false" \? <CreditsSheet \/> : <BuyCreditsDialog \/>/);
  });
});
