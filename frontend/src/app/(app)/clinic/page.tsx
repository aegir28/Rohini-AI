"use client";

import { ClinicWorkspace } from "@/components/clinic/clinic-workspace";
import { PageHeader } from "@/components/layout/page-header";
import { useUiLang } from "@/features/family/language";
import { tcl } from "@/i18n/clinic-text";

/** /clinic: a clinic's own workspace. Reached only from a sidebar entry that exists for the clinic's own members. */
export default function ClinicPage() {
  const lang = useUiLang();
  return (
    <>
      <PageHeader title={tcl("clinic.title", {}, lang)} />
      <ClinicWorkspace />
    </>
  );
}
