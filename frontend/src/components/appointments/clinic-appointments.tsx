"use client";

import { useState } from "react";
import Link from "next/link";
import { CalendarCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState, LoadingState } from "@/components/medical/states";
import type { ClinicAppointment } from "@/domain/appointments";
import { useClinicAppointments } from "@/features/appointments/hooks";
import { useUiLang } from "@/features/family/language";
import { tap } from "@/i18n/appointments-text";
import { api } from "@/lib/api";
import { clinicCaseHref } from "@/lib/clinic-paths";
import { dayLabel, slotLabel, StatusPill } from "./appointment-parts";

function Row({ partnerId, item }: { partnerId: string; item: ClinicAppointment }) {
  const lang = useUiLang();
  const [reply, setReply] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const decide = async (status: "confirmed" | "declined") => {
    setBusy(true);
    setFailed(false);
    try {
      await api.decideClinicAppointment(partnerId, item.id, status, reply.trim() || undefined);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };
  return (
    <li className="surface space-y-3 p-4" data-testid="clinic-appointment">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-medium" data-testid="clinic-appointment-label">{item.patientLabel ?? tap("appt.aPatient", {}, lang)}</p>
        <StatusPill status={item.status} lang={lang} />
      </div>
      <p className="flex flex-wrap items-center gap-2 text-muted-foreground">
        {dayLabel(item.date, lang)} · {slotLabel(item.slot, lang)}
        <span
          className={item.isNewPatient ? "rounded-full bg-primary px-2 py-0.5 text-xs font-bold text-primary-foreground" : "rounded-full bg-secondary px-2 py-0.5 text-xs"}
          data-testid="clinic-appointment-new"
        >
          {item.isNewPatient ? tap("appt.clinicNew", {}, lang) : tap("appt.clinicBack", {}, lang)}
        </span>
      </p>
      {item.reply && <p className="text-base">{item.reply}</p>}
      {item.linkId && (
        <Link href={clinicCaseHref(partnerId, item.linkId)} className="inline-flex min-h-10 items-center text-sm font-medium text-primary underline underline-offset-4">
          {tap("appt.openCase", {}, lang)}
        </Link>
      )}
      {item.status === "requested" && (
        <div className="space-y-2">
          <label htmlFor={`reply-${item.id}`} className="text-sm font-medium">{tap("appt.reply", {}, lang)}</label>
          <input
            id={`reply-${item.id}`}
            value={reply}
            maxLength={200}
            placeholder={tap("appt.replyHint", {}, lang)}
            onChange={(e) => setReply(e.target.value)}
            className="block h-11 w-full rounded-xl border bg-card px-3 text-base"
          />
          <div className="flex gap-2">
            <Button disabled={busy} onClick={() => void decide("confirmed")}>{tap("appt.confirm", {}, lang)}</Button>
            <Button variant="outline" disabled={busy} onClick={() => void decide("declined")}>{tap("appt.decline", {}, lang)}</Button>
          </div>
          {failed && <p role="alert" className="text-sm text-destructive">{tap("appt.decideError", {}, lang)}</p>}
        </div>
      )}
    </li>
  );
}

/** A clinic's appointment requests, waiting ones first. Each can be confirmed or declined with a short note. */
export function ClinicAppointments({ partnerId, anchorId }: { partnerId: string; anchorId?: string }) {
  const lang = useUiLang();
  const list = useClinicAppointments(partnerId);
  return (
    <section id={anchorId} className="scroll-mt-4 space-y-3" aria-label={tap("appt.clinicTitle", {}, lang)}>
      <h2 className="font-heading text-lg text-ink">{tap("appt.clinicTitle", {}, lang)}</h2>
      {list.status === "loading" && !list.data && <LoadingState rows={2} />}
      {list.data && list.data.length === 0 && <EmptyState icon={CalendarCheck} title={tap("appt.clinicEmpty", {}, lang)} />}
      {list.data && list.data.length > 0 && (
        <ul className="space-y-2">{list.data.map((i) => <Row key={i.id} partnerId={partnerId} item={i} />)}</ul>
      )}
    </section>
  );
}
