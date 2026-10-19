"use client";

import { useEffect, useState } from "react";
import type { Lang } from "@/domain/case-report";
import { readDefaultLanguage } from "@/features/settings/report-language";

/** The language of the family screens: the person's saved language choice (automatic reads as English). */
export function useUiLang(): Lang {
  const [lang, setLang] = useState<Lang>("en");
  useEffect(() => {
    const saved = readDefaultLanguage();
    setLang(saved === "auto" ? "en" : saved);
  }, []);
  return lang;
}
