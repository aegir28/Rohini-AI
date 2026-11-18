"use client";

import { PageHeader } from "@/components/layout/page-header";
import { MyAppointments } from "@/components/appointments/my-appointments";
import { useUiLang } from "@/features/family/language";
import { tap } from "@/i18n/appointments-text";

/** /appointments: the patient's own requests and what each clinic answered. */
export default function AppointmentsPage() {
  const lang = useUiLang();
  return (
    <>
      <PageHeader title={tap("appt.mineTitle", {}, lang)} description={tap("appt.mineIntro", {}, lang)} />
      <MyAppointments />
    </>
  );
}
