import { BRAND } from "@/config/brand";
import { en, type MessageKey } from "./en";
import { hi } from "./hi";

export type { MessageKey };
export type Locale = "en" | "hi";

const catalogues: Record<Locale, Record<string, string>> = { en, hi };
let activeLocale: Locale = "en";

/** The language of every `t()` call from now on. LocaleBoundary sets it from the person's saved language. */
export function setLocale(locale: Locale) {
  activeLocale = locale;
}

export function currentLocale(): Locale {
  return activeLocale;
}

/** Translate a key. `{brand}` and any `{vars}` are interpolated. Hindi falls back to English for a key it lacks. */
export function t(key: MessageKey, vars: Record<string, string | number> = {}): string {
  const template = catalogues[activeLocale][key] ?? en[key] ?? key;
  const all: Record<string, string | number> = { brand: BRAND.name, ...vars };
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(all[name] ?? `{${name}}`));
}

/** Dynamic-key helper for keys built from data (e.g. `verify.${status}`). */
export function tk(key: string, vars?: Record<string, string | number>): string {
  return t(key as MessageKey, vars);
}

let byEnglish: Map<string, MessageKey> | null = null;

/**
 * Translate a sentence that the code produces in English (an error message, a label from a table) by looking it up
 * among the English texts of the catalogue. A text that is not in the catalogue is returned unchanged. Use it where
 * such a string is SHOWN, not where it is built, so the language is the one the person has chosen right now.
 */
export function tr(text: string): string {
  if (activeLocale === "en") return text;
  if (byEnglish === null) {
    byEnglish = new Map();
    for (const [key, value] of Object.entries(en)) if (!byEnglish.has(value)) byEnglish.set(value, key as MessageKey);
  }
  const key = byEnglish.get(text);
  return key ? t(key) : text;
}
