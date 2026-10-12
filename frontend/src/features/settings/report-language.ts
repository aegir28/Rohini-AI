import type { ReportLanguage } from "@/domain/types";

/** The language choices, as the person sees them. The names are written in their own language. */
export const REPORT_LANGUAGES: { value: ReportLanguage; label: string; hint: string }[] = [
  { value: "en", label: "English", hint: "Plain English" },
  { value: "hi", label: "हिन्दी", hint: "Hindi, in Devanagari" },
  { value: "hinglish", label: "Hinglish", hint: "Hindi in English letters" },
];

export const LANGUAGE_QUESTION = "Which language do you want your report in?";

const KEY = "sevoai.reportLanguage.v1";

/** The language to preselect for a new case (this device's last choice). The case itself stores the real choice. */
export function readDefaultLanguage(): ReportLanguage {
  try {
    const v = window.localStorage.getItem(KEY);
    return v === "hi" || v === "hinglish" ? v : "en";
  } catch {
    return "en";
  }
}

export function saveDefaultLanguage(language: ReportLanguage) {
  try {
    window.localStorage.setItem(KEY, language);
  } catch {
    /* a convenience only */
  }
}

export const languageName = (language: ReportLanguage | undefined): string =>
  REPORT_LANGUAGES.find((l) => l.value === (language ?? "en"))?.label ?? "English";
