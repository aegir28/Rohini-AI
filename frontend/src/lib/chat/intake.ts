import { t } from "@/i18n";
/**
 * Plain, UI-free rules for starting a conversation. Nothing here talks to the backend: it only decides what the
 * person may send.
 */

/** What the person wants help with. The first value is stored on the case as its "intent". */
export const INTENTS = [
  "Understanding my diagnosis",
  "Understanding my treatment",
  "Preparing for a second opinion",
  "Understanding my reports",
  "Something else",
] as const;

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
    ? t("intake.moreWords")
    : null;
}

/** Whole years between 1 and 120, or null. Accepts surrounding spaces; rejects decimals and text. */
export function parseAge(raw: string): number | null {
  const s = raw.trim();
  if (!/^\d{1,3}$/.test(s)) return null;
  const n = Number(s);
  return n >= 1 && n <= 120 ? n : null;
}

/**
 * The age the person wrote about the patient ("52-year-old man", "aged 52", "52 साल का"), or null. It only reads an
 * age written about the patient: durations such as "diabetes for 8 years" are never taken for an age.
 */
export function statedAge(text: string): number | null {
  const patterns = [
    /\b(\d{1,3})[\s-]*(?:years?|yrs?)[\s-]*old\b/i,
    /\b(\d{1,3})\s*(?:y\/o|y\.o\.|yo)\b/i,
    /\bage[d]?\s*(?:of|is|:)?\s*(\d{1,3})\b/i,
    /(\d{1,3})\s*(?:साल|वर्ष)\s*(?:का|की|के)/,
  ];
  for (const re of patterns) {
    const m = re.exec(text);
    if (m) {
      const n = Number(m[1]);
      if (n >= 1 && n <= 120) return n;
    }
  }
  return null;
}

/** An age in the text counts as different from the saved one when it is two or more years away (birthdays are not a mismatch). */
export const ageDiffers = (stated: number | null, saved: number): stated is number => stated !== null && Math.abs(stated - saved) >= 2;
