"use client";

import { HistoryBack } from "@/components/layout/history-back";
import { PageHeader } from "@/components/layout/page-header";
import { GrievanceCard } from "@/components/privacy/grievance-card";
import { useUiLang } from "@/features/family/language";
import { tdr } from "@/i18n/data-rights-text";

/** Who to write to about personal data: the configured support contact and grievance officer, and the concern form. */
export default function ContactPage() {
  const lang = useUiLang();
  return (
    <div className="mx-auto max-w-lg space-y-6" data-testid="contact-page">
      <HistoryBack fallback="/profile/privacy" />
      <PageHeader title={tdr("dr.contact.title", {}, lang)} />
      <GrievanceCard lang={lang} />
    </div>
  );
}
