"use client";

import Link from "next/link";
import { CalendarCheck, Phone } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState, LoadingState } from "@/components/medical/states";
import { useMyAppointments } from "@/features/appointments/hooks";
import { useUiLang } from "@/features/family/language";
import { tap } from "@/i18n/appointments-text";
import { api } from "@/lib/api";
import { dayLabel, slotLabel, StatusPill } from "./appointment-parts";

/** The patient's own requests, and what each clinic answered. A confirmed one shows the clinic's note and a call button. */
export function MyAppointments() {
  const lang = useUiLang();
  const list = useMyAppointments();
  if (list.status === "loading" && !list.data) return <LoadingState rows={2} />;
  if (!list.data || list.data.length === 0) {
    return <EmptyState icon={CalendarCheck} title={tap("appt.mineEmpty", {}, lang)} action={{ label: tap("appt.find", {}, lang), href: "/nearby" }} />;
  }
  return (
    <ul className="space-y-3" data-testid="my-appointments">
      {list.data.map((a) => (
        <li key={a.id} className="surface space-y-2 p-4" data-testid="my-appointment">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-medium">{a.clinicLabel}</p>
            <StatusPill status={a.status} lang={lang} />
          </div>
          <p className="text-muted-foreground">{dayLabel(a.date, lang)} · {slotLabel(a.slot, lang)}</p>
          {a.reply && (
            <p className="rounded-lg bg-secondary px-3 py-2 text-base">
              <span className="text-sm text-muted-foreground">{tap("appt.clinicSaid", {}, lang)}: </span>
              {a.reply}
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            {a.status === "confirmed" && a.clinicPhone && (
              <a
                href={`tel:${a.clinicPhone.replace(/[^+\d]/g, "")}`}
                className="inline-flex h-10 items-center gap-2 rounded-full border px-4 text-sm font-medium hover:bg-foreground/5"
              >
                <Phone aria-hidden className="size-4" /> {tap("appt.call", {}, lang)}
              </a>
            )}
            {(a.status === "requested" || a.status === "confirmed") && (
              <Button variant="outline" onClick={() => void api.cancelAppointment(a.id)}>
                {tap("appt.cancel", {}, lang)}
              </Button>
            )}
          </div>
        </li>
      ))}
      <li className="sr-only"><Link href="/nearby">{tap("appt.find", {}, lang)}</Link></li>
    </ul>
  );
}
