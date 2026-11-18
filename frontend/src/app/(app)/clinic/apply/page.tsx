"use client";

import { PageHeader } from "@/components/layout/page-header";
import { ApplyClinic } from "@/components/appointments/apply-clinic";
import { useUiLang } from "@/features/family/language";
import { tap } from "@/i18n/appointments-text";

/** /clinic/apply: a clinic, hospital, lab or doctor asks to be registered. A person checks it before anything is listed. */
export default function ApplyClinicPage() {
  const lang = useUiLang();
  return (
    <>
      <PageHeader title={tap("apply.title", {}, lang)} />
      <ApplyClinic />
    </>
  );
}
