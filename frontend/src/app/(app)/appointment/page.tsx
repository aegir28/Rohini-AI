"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/layout/page-header";
import { RequestAppointment } from "@/components/appointments/request-appointment";
import { useUiLang } from "@/features/family/language";
import { tap } from "@/i18n/appointments-text";

function Body() {
  const lang = useUiLang();
  const code = (useSearchParams().get("code") ?? "").toUpperCase().replace(/[^A-Z0-9]/g, "");
  return (
    <>
      <PageHeader title={tap("appt.title", {}, lang)} />
      {code ? <RequestAppointment code={code} /> : null}
    </>
  );
}

/** /appointment?code=CLINIC: a patient asks that clinic for a day and a part of the day. */
export default function AppointmentPage() {
  return (
    <Suspense fallback={null}>
      <Body />
    </Suspense>
  );
}
