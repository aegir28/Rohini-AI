/**
 * Plain, UI-free rules for starting a conversation. Nothing here talks to the backend: it only decides what the
 * person may send, and which starter prompts the empty chat offers.
 */

/** What the person wants help with. The first value is stored on the case as its "intent". */
export const INTENTS = [
  "Understanding my diagnosis",
  "Understanding my treatment",
  "Preparing for a second opinion",
  "Understanding my reports",
  "Something else",
] as const;

export interface Starter {
  id: string;
  /** The short label on the chip. */
  label: string;
  intent: (typeof INTENTS)[number];
  /** Fills the message box so the person can finish the sentence in their own words. */
  prompt: string;
}

/** The empty chat's starter actions. Each one only fills the composer; nothing is sent for the person. */
export const STARTERS: readonly Starter[] = [
  {
    id: "reports",
    label: "Help me understand my reports",
    intent: "Understanding my reports",
    prompt: "I have some reports I don't fully understand. ",
  },
  {
    id: "diagnosis",
    label: "Explain my diagnosis",
    intent: "Understanding my diagnosis",
    prompt: "My doctor told me I have … and I'd like to understand what that means. ",
  },
  {
    id: "treatment",
    label: "Understand my treatment plan",
    intent: "Understanding my treatment",
    prompt: "My doctor recommended … and I'm not sure about it. ",
  },
  {
    id: "second-opinion",
    label: "Prepare for a second opinion",
    intent: "Preparing for a second opinion",
    prompt: "I'm going to see another doctor and want to be ready. ",
  },
];

/** Symptoms that stop everything and show the urgent-care screen. The safety check always runs first. */
export const RED_FLAGS = [
  { id: "chest_pain_now", label: "Chest pain happening right now" },
  { id: "stroke_signs", label: "Signs of a stroke: face drooping, slurred speech, sudden weakness" },
  { id: "breathless_rest", label: "Struggling to breathe, even at rest" },
  { id: "heavy_bleeding", label: "Heavy bleeding that won’t stop" },
  { id: "self_harm", label: "Thoughts of harming myself" },
] as const;

export const MIN_CONCERN_CHARS = 8;

/** A message that starts a case needs a little substance. Returns the message to show, or null when it is fine. */
export function concernError(text: string): string | null {
  return text.trim().length < MIN_CONCERN_CHARS
    ? "Tell me a little more, in your own words. A sentence or two is plenty."
    : null;
}

/** Whole years between 1 and 120, or null. Accepts surrounding spaces; rejects decimals and text. */
export function parseAge(raw: string): number | null {
  const s = raw.trim();
  if (!/^\d{1,3}$/.test(s)) return null;
  const n = Number(s);
  return n >= 1 && n <= 120 ? n : null;
}
