"use client";

import { api } from "@/lib/api";
import { invalidateQueries, useQuery } from "@/lib/use-query";

/** The person's credits (balance, price, whether buying is available). Reload it after buying or starting an analysis. */
export const useCredits = () => useQuery("credits", () => api.getCredits());

const OPEN_EVENT = "jenny:buy-credits";

/** Ask the shell to open the "Add credits" window (from the sidebar, or when an analysis needs a credit). */
export function openBuyCredits() {
  if (typeof window !== "undefined") window.dispatchEvent(new Event(OPEN_EVENT));
}

export function onOpenBuyCredits(handler: () => void): () => void {
  window.addEventListener(OPEN_EVENT, handler);
  return () => window.removeEventListener(OPEN_EVENT, handler);
}

/**
 * After starting an analysis: the balance changed, and a start refused for lack of credits opens "Add credits".
 * Returns true when it was the lack of credits (the caller may then skip its own error text).
 */
export function afterStart(error?: unknown): boolean {
  invalidateQueries();
  if (isOutOfCredits(error)) {
    openBuyCredits();
    return true;
  }
  return false;
}

/** True when an error from starting an analysis means "no credits left". */
export function isOutOfCredits(error: unknown): boolean {
  return typeof error === "object" && error !== null && (error as { code?: unknown }).code === "INSUFFICIENT_CREDITS";
}
