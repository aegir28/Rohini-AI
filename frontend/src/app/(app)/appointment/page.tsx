"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/layout/page-header";
import { RequestAppointment } from "@/components/appointments/request-appointment";
import { useUiLang } from "@/features/family/language";
import { tap } from "@/i18n/appointments-text";

function Body() {
  const lang = useUiLang();
  const params = useSearchParams();
  const code = (params.get("code") ?? "").toUpperCase().replace(/[^A-Z0-9]/g, "");
  // The clinic phone from Nearby (digits and a leading plus only) and a case the patient chose to send from the result screen.
  const phone = (params.get("phone") ?? "").replace(/[^+\d]/g, "") || undefined;
  const caseId = params.get("case") || undefined;
  return (
    <>
      <PageHeader title={tap("appt.title", {}, lang)} />
      {code ? <RequestAppointment code={code} phone={phone} initialCaseId={caseId} /> : null}
    </>
  );
}

/** /appointment?code=CLINIC[&case=..&run=..&phone=..]: a patient asks that clinic for a day and a part of the day. */
export default function AppointmentPage() {
  return (
    <Suspense fallback={null}>
      <Body />
    </Suspense>
  );
}
