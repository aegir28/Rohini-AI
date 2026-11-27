"use client";

import { useState } from "react";
import { Search } from "lucide-react";
import { LoadingState } from "@/components/medical/states";
import type { Lang } from "@/domain/case-report";
import type { ClinicBooking } from "@/domain/visit-clinic";
import { patientsFrom, searchPatients, type PatientRow } from "@/lib/visit-clinic/logic";
import { istWhen } from "@/lib/visit-clinic/logic";
import { tvc } from "@/i18n/visit-clinic-text";
import { inputClass, StatusBadge, TAP } from "./parts";

function Access({ row, lang }: { row: PatientRow; lang: Lang }) {
  const text = row.access === "brief" ? tvc("vc.pt.access.brief", {}, lang) : row.access === "withdrawn" ? tvc("vc.withdrawn", {}, lang) : tvc("vc.notShared", {}, lang);
  return <span className="text-sm text-muted-foreground" data-testid="patient-access">{text}</span>;
}

function Row({ row, lang }: { row: PatientRow; lang: Lang }) {
  const [open, setOpen] = useState(false);
  const meta = [row.age !== undefined ? tvc("vc.age", { n: row.age }, lang) : undefined, row.sex ? tvc(`vc.sex.${row.sex}`, {}, lang) : undefined].filter(Boolean).join(", ");
  return (
    <li className="surface p-4" data-testid="patient-row">
      <button type="button" className={`${TAP} flex w-full flex-wrap items-center justify-between gap-2 text-left`} aria-expanded={open} onClick={() => setOpen((v) => !v)}>
        <span className="space-y-0.5">
          <span className="block text-lg font-medium" data-testid="patient-name">{row.name}</span>
          {meta && <span className="block text-sm text-muted-foreground">{meta}</span>}
          <span className="block text-sm text-muted-foreground">{row.lastVisit ? tvc("vc.pt.lastVisit", { when: istWhen(row.lastVisit, lang) }, lang) : tvc("vc.pt.noVisit", {}, lang)}</span>
          <Access row={row} lang={lang} />
          {row.blocked && <span className="block text-sm text-destructive">{tvc("vc.pt.blocked", {}, lang)}</span>}
        </span>
        <StatusBadge status={row.status} lang={lang} />
      </button>
      {open && (
        <div className="mt-3 space-y-2 border-t pt-3" data-testid="patient-history">
          <p className="font-medium">{tvc("vc.pt.history", {}, lang)}</p>
          <ul className="space-y-1">
            {row.history.map((b) => (
              <li key={b.id} className="flex flex-wrap items-center justify-between gap-2 text-base">
                <span>{istWhen(b.slotStart, lang)}</span>
                <StatusBadge status={b.status} lang={lang} />
              </li>
            ))}
          </ul>
        </div>
      )}
    </li>
  );
}

/**
 * PATIENTS: the people who have booked here, by the name as shared, with search and each person's request history with
 * this clinic. Only what the patient consented to is shown; a revoked share reads "Access withdrawn".
 */
export function PatientsList({ bookings, lang }: { bookings: ClinicBooking[] | undefined; lang: Lang }) {
  const [q, setQ] = useState("");
  if (!bookings) return <LoadingState rows={3} />;
  const { rows, withoutName } = patientsFrom(bookings);
  const shown = searchPatients(rows, q);
  return (
    <div className="space-y-4" data-testid="patients">
      <div className="relative">
        <Search aria-hidden className="pointer-events-none absolute left-3 top-3.5 size-4 text-muted-foreground" />
        <label htmlFor="vc-search" className="sr-only">{tvc("vc.pt.search", {}, lang)}</label>
        <input id="vc-search" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={tvc("vc.pt.search", {}, lang)} className={`${inputClass} pl-9`} />
      </div>
      {rows.length === 0 && <p className="text-muted-foreground">{tvc("vc.pt.none", {}, lang)}</p>}
      {rows.length > 0 && shown.length === 0 && <p className="text-muted-foreground">{tvc("vc.pt.noMatch", {}, lang)}</p>}
      <ul className="space-y-3">{shown.map((r) => <Row key={r.key} row={r} lang={lang} />)}</ul>
      {withoutName > 0 && <p className="text-sm text-muted-foreground">{tvc("vc.pt.withoutName", { n: withoutName }, lang)}</p>}
      <p className="text-sm text-muted-foreground">{tvc("vc.pt.sameName", {}, lang)}</p>
    </div>
  );
}
