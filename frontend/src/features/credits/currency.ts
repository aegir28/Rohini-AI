"use client";

import { useCallback, useState } from "react";
import type { Lang } from "@/domain/case-report";

/** The two currencies reports are sold in. Each plan has its own fixed price in each; nothing is converted by a rate. */
export type Currency = "INR" | "USD";

/**
 * The currencies reports are sold in. Today: rupees only. With one entry the app always shows rupees and offers no
 * "Change currency" link. (The database still stores a USD price for every plan, because its rules require one; it is
 * never shown.) Add "USD" here, and nothing else in the app, to sell in dollars again.
 */
export const CURRENCIES: readonly Currency[] = ["INR"];

const KEY = "jenny:currency";

/** "₹2,499", "₹199", "$1.99", "$24.99". Amounts are in minor units (paise, cents). Zero is "₹0" / "$0". */
export function formatMoney(minor: number, currency: Currency): string {
  if (currency === "INR") {
    const whole = minor % 100 === 0;
    return `₹${(minor / 100).toLocaleString("en-IN", { minimumFractionDigits: whole ? 0 : 2, maximumFractionDigits: 2 })}`;
  }
  if (minor === 0) return "$0";
  return `$${(minor / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

/**
 * The price of one report in a plan, as shown on its card: whole rupees ("₹160") or dollars and cents ("$1.60"). The plan's
 * price is divided by its reports and rounded to the nearest paisa or cent first, so the shown value never depends on
 * floating-point luck (for example $24.99 / 20 reports is 124.95 cents, which shows as $1.25).
 */
export function perReport(minor: number, reports: number, currency: Currency): string {
  const eachMinor = Math.round(minor / reports);
  return currency === "INR" ? `₹${Math.round(eachMinor / 100)}` : `$${(eachMinor / 100).toFixed(2)}`;
}

/** A plain-language guess for a first visit: India (time zone, region or Hindi) pays in rupees, everyone else in dollars. */
export function guessCurrency(lang: Lang = "en"): Currency {
  try {
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    if (zone === "Asia/Kolkata" || zone === "Asia/Calcutta") return "INR";
  } catch {
    /* fall through to the language checks */
  }
  if (lang === "hi" || lang === "hinglish") return "INR";
  if (typeof navigator !== "undefined") {
    const tags = [navigator.language, ...(navigator.languages ?? [])].filter(Boolean);
    if (tags.some((t) => /(^|-)IN$/i.test(t) || /^hi(-|$)/i.test(t))) return "INR";
  }
  return "USD";
}

export function readSavedCurrency(): Currency | null {
  try {
    const v = window.localStorage.getItem(KEY);
    return v === "INR" || v === "USD" ? v : null;
  } catch {
    return null;
  }
}

function saveCurrency(currency: Currency) {
  try {
    window.localStorage.setItem(KEY, currency);
  } catch {
    /* the choice just is not remembered */
  }
}

/**
 * The currency shown. With one sold currency it is that one. With several: the person's saved choice, otherwise a guess,
 * and "Change currency" flips it and remembers it.
 */
export function useCurrency(lang: Lang, sold: readonly Currency[] = CURRENCIES): [Currency, () => void] {
  const only = sold.length === 1 ? sold[0] : null;
  const [currency, setCurrency] = useState<Currency>(() => only ?? (typeof window === "undefined" ? "USD" : (readSavedCurrency() ?? guessCurrency(lang))));
  const change = useCallback(() => {
    if (only) return;
    setCurrency((c) => {
      const next: Currency = c === "INR" ? "USD" : "INR";
      saveCurrency(next);
      return next;
    });
  }, [only]);
  return [currency, change];
}
