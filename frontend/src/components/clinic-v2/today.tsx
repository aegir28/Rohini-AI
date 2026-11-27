"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { ErrorState, LoadingState } from "@/components/medical/states";
import type { Lang } from "@/domain/case-report";
import type { ClinicBooking } from "@/domain/visit-clinic";
import { useSettings } from "@/features/visit-clinic/hooks";
import { visitClinicApi } from "@/lib/api/visit-clinic";
import { canMarkAttendance, insights, istDayLabel, istTime, istWeekdayShort, queue, todaysAppointments, waitingTooLong, weekStrip } from "@/lib/visit-clinic/logic";
import { tvc } from "@/i18n/visit-clinic-text";
import { cn } from "@/lib/utils";
import { errorKey, Message, patientLine, Section, StatusBadge, TAP } from "./parts";
import { RequestCard } from "./requests";

function TodayRow({ pid, b, lang, now, onChanged }: { pid: string; b: ClinicBooking; lang: Lang; now: number; onChanged: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const mark = async (attendance: "came" | "no_show") => {
    setBusy(true);
    setError(null);
    try {
      await visitClinicApi.attendance(pid, b.id, attendance);
      onChanged();
    } catch (e) {
      setError(tvc(errorKey(e), {}, lang));
    } finally {
      setBusy(false);
    }
  };
  const ready = canMarkAttendance(b, now);
  return (
    <li className="surface space-y-2 p-4" data-testid="today-row">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-lg font-medium">
          <span className="tabular-nums">{istTime(b.slotStart, lang)}</span> · {patientLine(b, lang)}
        </p>
        {b.status !== "confirmed" && <StatusBadge status={b.status} lang={lang} />}
      </div>
      {b.reply && <p className="text-sm text-muted-foreground">{tvc("vc.reply", { text: b.reply }, lang)}</p>}
      {b.status === "confirmed" && (
        <>
          <div className="grid grid-cols-2 gap-2">
            <Button className={TAP} disabled={busy || !ready} onClick={() => void mark("came")}>{tvc("vc.came", {}, lang)}</Button>
            <Button variant="outline" className={TAP} disabled={busy || !ready} onClick={() => void mark("no_show")}>{tvc("vc.didNotCome", {}, lang)}</Button>
          </div>
          {!ready && <p className="text-sm text-muted-foreground">{tvc("vc.attendanceLater", {}, lang)}</p>}
        </>
      )}
      {error && <Message kind="error">{error}</Message>}
    </li>
  );
}

function Tile({ value, label, id }: { value: number; label: string; id: string }) {
  return (
    <div className="surface p-3" data-testid={`insight-${id}`}>
      <p className="font-heading text-2xl text-ink">{value}</p>
      <p className="text-sm text-muted-foreground">{label}</p>
    </div>
  );
}

/** This month's counts. Counts only: no time-saved claim, no ranking, no comparison with other clinics. */
export function InsightsCard({ bookings, expiryHours, lang, now }: { bookings: ClinicBooking[]; expiryHours: number; lang: Lang; now: number }) {
  const i = insights(bookings, expiryHours, now);
  return (
    <Section title={tvc("vc.in.title", {}, lang)} id="vc-insights">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5" data-testid="insights">
        <Tile id="requests" value={i.requests} label={tvc("vc.in.requests", {}, lang)} />
        <Tile id="answered" value={i.answeredInTime} label={tvc("vc.in.answered", {}, lang)} />
        <Tile id="unanswered" value={i.unanswered} label={tvc("vc.in.unanswered", {}, lang)} />
        <Tile id="cancelled" value={i.cancelled} label={tvc("vc.in.cancelled", {}, lang)} />
        <Tile id="noshows" value={i.noShows} label={tvc("vc.in.noShows", {}, lang)} />
      </div>
      <p className="text-sm text-muted-foreground">{tvc("vc.in.note", {}, lang)}</p>
    </Section>
  );
}

/**
 * HOME. At the top, the approvals queue; below it today's confirmed appointments in time order with Came / Did not
 * come, then a compact week strip and this month's counts.
 */
export function TodayHome({ pid, bookings, reload, lang, now, onOpen, onOpenDay }: { pid: string; bookings: { data: ClinicBooking[] | undefined; status: string }; reload: () => void; lang: Lang; now: number; onOpen: (id: string) => void; onOpenDay: (day: string) => void }) {
  const settings = useSettings(pid);
  const [flash, setFlash] = useState<string | null>(null);
  if (bookings.status === "error" && !bookings.data) return <ErrorState body={tvc("vc.err.load", {}, lang)} onRetry={reload} />;
  if (!bookings.data) return <LoadingState rows={3} />;
  const all = bookings.data;
  const waiting = queue(all, now);
  const today = todaysAppointments(all, now);
  const week = weekStrip(all, now);
  const expiryHours = settings.data?.expiryHours ?? 24;
  const slow = waitingTooLong(all, expiryHours, now);
  const changed = (message?: string) => {
    if (message) setFlash(message);
    reload();
  };
  return (
    <div className="space-y-8">
      {flash && <Message kind="ok">{flash}</Message>}
      <Section title={waiting.length === 1 ? tvc("vc.queue.one", {}, lang) : tvc("vc.queue.count", { n: waiting.length }, lang)} id="vc-queue">
        {slow > 0 && <Message kind="error">{tvc("vc.nudge", { n: slow, hours: expiryHours }, lang)}</Message>}
        {waiting.length === 0 && <p className="text-muted-foreground" data-testid="queue-empty">{tvc("vc.queue.none", {}, lang)}</p>}
        <ul className="space-y-3" data-testid="queue">
          {waiting.map((b) => (
            <RequestCard key={b.id} pid={pid} booking={b} lang={lang} onOpen={onOpen} onChanged={changed} />
          ))}
        </ul>
      </Section>

      <Section title={tvc("vc.today.title", {}, lang)} id="vc-today">
        {today.length === 0 && <p className="text-muted-foreground">{tvc("vc.today.none", {}, lang)}</p>}
        <ul className="space-y-3">
          {today.map((b) => (
            <TodayRow key={b.id} pid={pid} b={b} lang={lang} now={now} onChanged={reload} />
          ))}
        </ul>
      </Section>

      <Section title={tvc("vc.week.title", {}, lang)} id="vc-week">
        <ol className="grid grid-cols-7 gap-1" data-testid="week-strip">
          {week.map((d, i) => (
            <li key={d.day}>
              <button type="button" onClick={() => onOpenDay(d.day)} aria-label={tvc("vc.week.open", { day: istDayLabel(d.day, lang) }, lang)} className={cn("flex min-h-14 w-full flex-col items-center justify-center rounded-xl border px-0.5 text-center", i === 0 ? "border-primary" : "bg-card")}>
                <span className="text-xs text-muted-foreground">{istWeekdayShort(d.day, lang)}</span>
                <span className="font-heading text-lg text-ink">{d.confirmed}</span>
              </button>
            </li>
          ))}
        </ol>
        <p className="text-sm text-muted-foreground">{tvc("vc.week.booked", { n: week.reduce((n, d) => n + d.confirmed, 0) }, lang)}</p>
      </Section>

      <InsightsCard bookings={all} expiryHours={expiryHours} lang={lang} now={now} />
    </div>
  );
}
