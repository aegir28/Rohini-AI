"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/layout/page-header";
import { MyAppointments } from "@/components/appointments/my-appointments";
import { MyBookings } from "@/components/visit/my-bookings";
import { useUiLang } from "@/features/family/language";
import { tap } from "@/i18n/appointments-text";
import { tvp } from "@/i18n/visit-patient-text";
import { visitFlowEnabled } from "@/lib/visit-flow";

/** Visit Flow v2 bookings. A notice opens `/appointments?booking=<id>`: that booking is shown first. */
function VisitBookings() {
  const lang = useUiLang();
  const focus = useSearchParams().get("booking");
  return (
    <>
      <PageHeader title={tvp("bk.title", {}, lang)} description={tvp("bk.intro", {}, lang)} />
      <MyBookings focusId={focus} />
    </>
  );
}

/** /appointments: the patient's own requests and what each clinic answered (the new bookings while the visit-flow flag is on). */
export default function AppointmentsPage() {
  const lang = useUiLang();
  if (visitFlowEnabled()) {
    return (
      <Suspense fallback={null}>
        <VisitBookings />
      </Suspense>
    );
  }
  return (
    <>
      <PageHeader title={tap("appt.mineTitle", {}, lang)} description={tap("appt.mineIntro", {}, lang)} />
      <MyAppointments />
    </>
  );
}
