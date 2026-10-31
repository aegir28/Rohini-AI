import type { ReportLanguage } from "@/domain/types";

export type ReportLanguagePreference = ReportLanguage | "auto";

/** The language choices, as the person sees them. The names are written in their own language. */
export const REPORT_LANGUAGES: { value: ReportLanguage; label: string; hint: string }[] = [
  { value: "en", label: "English", hint: "Plain English" },
  { value: "hi", label: "हिन्दी", hint: "Hindi, in Devanagari" },
  { value: "hinglish", label: "Hinglish", hint: "Hindi in English letters" },
];

export const REPORT_LANGUAGE_PREFERENCES: { value: ReportLanguagePreference; label: string; hint: string }[] = [
  { value: "auto", label: "Automatic", hint: "Match my message" },
  ...REPORT_LANGUAGES,
];

export const LANGUAGE_QUESTION = "Which language do you want your report in?";

const KEY = "sevoai.reportLanguage.v1";

export function readDefaultLanguage(): ReportLanguagePreference {
  try {
    const v = window.localStorage.getItem(KEY);
    return v === "en" || v === "hi" || v === "hinglish" || v === "auto" ? v : "auto";
  } catch {
    return "auto";
  }
}

/** Fired when the language is saved, so every screen in the app changes its words at once. */
export const LANGUAGE_EVENT = "rohini:language";

export function saveDefaultLanguage(language: ReportLanguagePreference) {
  try {
    window.localStorage.setItem(KEY, language);
  } catch {
    /* a convenience only */
  }
  try {
    window.dispatchEvent(new Event(LANGUAGE_EVENT));
  } catch {
    /* no page to tell (a test, or storage-less context) */
  }
}

/** Detects script first, then common Hindi transliteration markers. Clinical values and names are untouched. */
export function detectReportLanguage(text: string): ReportLanguage {
  const devanagari = (text.match(/[\u0900-\u097f]/g) ?? []).length;
  const latinWords = text.toLowerCase().match(/[a-z]+/g) ?? [];
  const hindiMarkers = new Set(["hai", "hain", "mujhe", "mera", "meri", "dard", "aur", "se", "ka", "ki", "ko", "mein", "nahi", "nahin", "kya", "yeh", "ya", "par", "ke"]);
  const markerHits = latinWords.filter((word) => hindiMarkers.has(word)).length;
  if (devanagari >= 2) return "hi";
  if (markerHits >= 2 && markerHits / Math.max(latinWords.length, 1) >= 0.08) return "hinglish";
  return "en";
}

export const languageName = (language: ReportLanguage | ReportLanguagePreference | undefined): string =>
  REPORT_LANGUAGE_PREFERENCES.find((l) => l.value === (language ?? "auto"))?.label ?? "Automatic";
