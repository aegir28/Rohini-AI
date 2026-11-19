"use client";

import { PageHeader } from "@/components/layout/page-header";
import { HelpFaq } from "@/components/help/help-faq";
import { useUiLang } from "@/features/family/language";
import { thp } from "@/i18n/help-text";

/** /help: short answers to common questions, and the first-use tour on demand. */
export default function HelpPage() {
  const lang = useUiLang();
  return (
    <>
      <PageHeader title={thp("help.title", {}, lang)} />
      <HelpFaq />
    </>
  );
}
