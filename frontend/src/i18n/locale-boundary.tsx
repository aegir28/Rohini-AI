"use client";

import { Fragment, type ReactNode } from "react";
import { useUiLang } from "@/features/family/language";
import { setLocale } from "./index";

/**
 * Makes every `t()` call in the app speak the person's saved language (Hindi, or English for English, Hinglish and
 * Automatic). The locale is set while rendering, before the children read it, and the subtree is re-created when the
 * language changes so every screen shows the new words at once (the language is changed rarely, in Settings).
 */
export function LocaleBoundary({ children }: { children: ReactNode }) {
  const lang = useUiLang();
  const locale = lang === "hi" ? "hi" : "en";
  setLocale(locale);
  return <Fragment key={locale}>{children}</Fragment>;
}
