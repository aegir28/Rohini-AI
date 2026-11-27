"use client";

import { PageHeader } from "@/components/layout/page-header";
import { FlagGate } from "@/components/visit/flag-gate";
import { Inbox } from "@/components/visit/notices";
import { useUiLang } from "@/features/family/language";
import { tvp } from "@/i18n/visit-patient-text";

/** /notices: news about the patient's bookings. The in-app inbox is the main way to hear back; push is an add-on. */
export default function NoticesPage() {
  const lang = useUiLang();
  return (
    <FlagGate>
      <PageHeader title={tvp("nt.title", {}, lang)} description={tvp("nt.intro", {}, lang)} />
      <Inbox />
    </FlagGate>
  );
}
