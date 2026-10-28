"use client";

import { useEffect, useState } from "react";
import type { Lang } from "@/domain/case-report";
import { LANGUAGE_EVENT, readDefaultLanguage } from "@/features/settings/report-language";

/**
 * The language of the app's screens: the person's saved language choice (automatic reads as English). It follows the
 * choice at once when it is changed in Settings, and sets the page language so Hindi uses the Devanagari font.
 */
export function useUiLang(): Lang {
  const [lang, setLang] = useState<Lang>("en");
  useEffect(() => {
    const read = () => {
      const saved = readDefaultLanguage();
      const next: Lang = saved === "auto" ? "en" : saved;
      setLang(next);
      document.documentElement.lang = next === "hi" ? "hi" : "en";
    };
    read();
    window.addEventListener(LANGUAGE_EVENT, read);
    return () => window.removeEventListener(LANGUAGE_EVENT, read);
  }, []);
  return lang;
}
