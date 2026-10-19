/**
 * Single source of truth for the product identity.
 * Change the name here and it propagates to the UI, metadata and copy.
 */
export const BRAND = {
  name: "Agent Jenny",
  tagline: "Know exactly what to ask your doctor.",
  description:
    "Decision-support and second-opinion preparation. Agent Jenny helps you understand your medical records and prepare questions for a qualified doctor.",
} as const;

export const EMERGENCY_NUMBERS = ["112", "108"] as const;
