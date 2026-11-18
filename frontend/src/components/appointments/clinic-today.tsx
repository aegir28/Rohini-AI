"use client";

import { useState } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { LoadingState } from "@/components/medical/states";
import type { Attendance, ClinicAppointment, Slot } from "@/domain/appointments";
import { useClinicAppointments } from "@/features/appointments/hooks";
import { useUiLang } from "@/features/family/language";
import { tap } from "@/i18n/appointments-text";
import { api } from "@/lib/api";
import { clinicCaseHref } from "@/lib/clinic-paths";
import { slotLabel } from "./appointment-parts";

const SLOTS: Slot[] = ["morning", "afternoon", "evening"];

/** A plain local date, `offset` days from `now`. */
export function localDay(now: Date, offset = 0): string {
  const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() + offset);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/** Confirmed appointments for today, and how many patients did not come in the last 30 days. */
export function summarise(items: ClinicAppointment[], now: Date) {
  const today = localDay(now);
  const from = localDay(now, -30);
  return {
    today: items.filter((i) => i.status === "confirmed" && i.date === today),
    waiting: items.filter((i) => i.status === "requested").length,
    noShows: items.filter((i) => i.attendance === "no_show" && i.date >= from && i.date <= today).length,
  };
}

function TodayRow({ partnerId, item }: { partnerId: string; item: ClinicAppointment }) {
  const lang = useUiLang();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const mark = async (attendance: Attendance) => {
    setBusy(true);
    setFailed(false);
    try {
      await api.markClinicAppointmentAttendance(partnerId, item.id, attendance);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };
  return (
    <li className="surface space-y-3 p-4" data-testid="today-appointment">
      <div className="flex flex-wrap items-center gap-2">
        <p className="font-medium" data-testid="today-label">{item.patientLabel ?? tap("appt.aPatient", {}, lang)}</p>
        {item.isNewPatient && (
          <span className="rounded-full bg-primary px-2 py-0.5 text-xs font-bold text-primary-foreground" data-testid="today-new">
            {tap("appt.clinicNew", {}, lang)}
          </span>
        )}
      </div>
      {item.reply && <p className="text-base">{item.reply}</p>}
      {item.linkId && (
        <Link href={clinicCaseHref(partnerId, item.linkId)} className="inline-flex min-h-12 items-center text-base font-medium text-primary underline underline-offset-4">
          {tap("appt.openCase", {}, lang)}
        </Link>
      )}
      {item.attendance ? (
        <p className="rounded-xl bg-secondary px-3 py-2 text-base font-medium" data-testid="today-attendance">
          {item.attendance === "came" ? tap("today.came", {}, lang) : tap("today.noShow", {}, lang)}
        </p>
      ) : (
        <div className="flex gap-2">
          <Button className="h-12 flex-1 rounded-2xl" disabled={busy} onClick={() => void mark("came")}>{tap("today.came", {}, lang)}</Button>
          <Button variant="outline" className="h-12 flex-1 rounded-2xl" disabled={busy} onClick={() => void mark("no_show")}>{tap("today.noShow", {}, lang)}</Button>
        </div>
      )}
      {failed && <p role="alert" className="text-sm text-destructive">{tap("today.error", {}, lang)}</p>}
    </li>
  );
}

/**
 * The top of the clinic's screen: today's confirmed appointments by part of the day, with "Came" / "Did not come",
 * one line saying how many requests still wait for an answer, and how many patients did not come in 30 days.
 */
export function ClinicToday({ partnerId, requestsId }: { partnerId: string; requestsId: string }) {
  const lang = useUiLang();
  const list = useClinicAppointments(partnerId);
  if (list.status === "loading" && !list.data) return <LoadingState rows={2} />;
  if (!list.data) return null;
  const { today, waiting, noShows } = summarise(list.data, new Date());
  const goToRequests = () => document.getElementById(requestsId)?.scrollIntoView?.({ behavior: "smooth", block: "start" });
  return (
    <section className="space-y-3" aria-label={tap("today.title", {}, lang)} data-testid="clinic-today">
      <h2 className="font-heading text-2xl text-ink">{tap("today.title", {}, lang)}</h2>
      {waiting > 0 && (
        <button
          type="button"
          onClick={goToRequests}
          data-testid="today-waiting"
          className="flex min-h-12 w-full items-center rounded-xl bg-primary/10 px-4 py-2 text-left text-base font-medium text-primary"
        >
          {waiting === 1 ? tap("today.waiting.one", {}, lang) : tap("today.waiting.many", { n: waiting }, lang)}
        </button>
      )}
      {today.length === 0 && <p className="text-muted-foreground" data-testid="today-empty">{tap("today.empty", {}, lang)}</p>}
      {SLOTS.map((slot) => {
        const rows = today.filter((i) => i.slot === slot);
        if (rows.length === 0) return null;
        return (
          <div key={slot} className="space-y-2" data-testid={`today-${slot}`}>
            <h3 className="text-base font-medium">{slotLabel(slot, lang)}</h3>
            <ul className="space-y-2">{rows.map((i) => <TodayRow key={i.id} partnerId={partnerId} item={i} />)}</ul>
          </div>
        );
      })}
      <div className="surface p-4" data-testid="stat-noshow">
        <p className="font-heading text-3xl text-ink">{noShows}</p>
        <p className="text-sm text-muted-foreground">{tap("today.noShowTile", {}, lang)}</p>
      </div>
    </section>
  );
}
