"use client";

import { PageHeader } from "@/components/layout/page-header";
import { FlagGate } from "@/components/visit/flag-gate";
import { SharedWithDoctors } from "@/components/visit/shared-with-doctors";
import { useUiLang } from "@/features/family/language";
import { tvp } from "@/i18n/visit-patient-text";

/** /profile/shares: Settings, then "Shared with doctors". Lists clinic-bound shares and lets the patient stop each one. */
export default function SharesPage() {
  const lang = useUiLang();
  return (
    <FlagGate>
      <PageHeader title={tvp("sh.title", {}, lang)} />
      <SharedWithDoctors />
    </FlagGate>
  );
}
