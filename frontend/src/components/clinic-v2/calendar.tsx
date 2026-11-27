"use client";

import { useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { LoadingState } from "@/components/medical/states";
import type { Lang } from "@/domain/case-report";
import type { ClinicBooking } from "@/domain/visit-clinic";
import { useClinicSlots, useClosures } from "@/features/visit-clinic/hooks";
import { visitClinicApi } from "@/lib/api/visit-clinic";
import { addDays, bookingsOnDay, istDay, istDayLabel, istTime } from "@/lib/visit-clinic/logic";
import { tvc } from "@/i18n/visit-clinic-text";
import { cn } from "@/lib/utils";
import { errorKey, inputClass, Message, patientLine, Section, StatusBadge, TAP } from "./parts";

function BookingRow({ pid, b, lang, onChanged }: { pid: string; b: ClinicBooking; lang: Lang; onChanged: (message?: string) => void }) {
  const [confirming, setConfirming] = useState(false);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const cancel = async () => {
    setBusy(true);
    setMessage(null);
    try {
      await visitClinicApi.cancel(pid, b.id, note);
      const text = tvc("vc.cal.cancelled", {}, lang);
      setMessage({ kind: "ok", text });
      setConfirming(false);
      onChanged(text);
    } catch (e) {
      setMessage({ kind: "error", text: tvc(errorKey(e), {}, lang) });
    } finally {
      setBusy(false);
    }
  };
  return (
    <li className="surface space-y-2 p-4" data-testid="day-booking">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-lg font-medium"><span className="tabular-nums">{istTime(b.slotStart, lang)}</span> · {patientLine(b, lang)}</p>
        <StatusBadge status={b.status} lang={lang} />
      </div>
      {b.status === "confirmed" && !confirming && (
        <Button variant="outline" className={TAP} onClick={() => setConfirming(true)}>{tvc("vc.cal.cancel", {}, lang)}</Button>
      )}
      {confirming && (
        <div className="space-y-2 rounded-xl border p-3" data-testid="cancel-panel">
          <p className="text-base">{tvc("vc.cal.cancelWarn", {}, lang)}</p>
          <label htmlFor={`cn-${b.id}`} className="text-sm font-medium">{tvc("vc.note.label", {}, lang)}</label>
          <input id={`cn-${b.id}`} value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} className={inputClass} />
          <p className="text-sm text-muted-foreground">{tvc("vc.noHealth", {}, lang)}</p>
          <div className="flex flex-wrap gap-2">
            <Button className={TAP} disabled={busy} onClick={() => void cancel()}>{tvc("vc.cal.cancelYes", {}, lang)}</Button>
            <Button variant="ghost" className={TAP} onClick={() => setConfirming(false)}>{tvc("vc.close", {}, lang)}</Button>
          </div>
        </div>
      )}
      {message && <Message kind={message.kind}>{message.text}</Message>}
    </li>
  );
}

/**
 * CALENDAR: one day at a time (confirmed and proposed bookings, slot occupancy), cancel a booking with a notice to the
 * patient, and close or reopen the day. Closing a day never cancels what is already on it: the count is shown.
 */
export function DayView({ pid, bookings, reload, lang, now, initialDay }: { pid: string; bookings: ClinicBooking[] | undefined; reload: () => void; lang: Lang; now: number; initialDay?: string }) {
  const today = istDay(now);
  const [day, setDay] = useState(initialDay ?? today);
  const slots = useClinicSlots(pid);
  const closures = useClosures(pid);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const closed = closures.data?.includes(day) ?? false;
  const list = bookings ? bookingsOnDay(bookings, day) : [];
  const daySlots = (slots.data ?? []).filter((s) => istDay(s.start) === day);
  const chips = Array.from({ length: 7 }, (_, i) => addDays(today, i));

  const toggleClosed = async () => {
    setMessage(null);
    try {
      const { affectedBookings } = await visitClinicApi.setClosure(pid, day, !closed);
      closures.reload();
      slots.reload();
      if (!closed && affectedBookings > 0) setMessage({ kind: "error", text: tvc("vc.cal.affected", { n: affectedBookings }, lang) });
      else setMessage({ kind: "ok", text: tvc("vc.saved", {}, lang) });
    } catch (e) {
      setMessage({ kind: "error", text: tvc(errorKey(e), {}, lang) });
    }
  };

  return (
    <div className="space-y-6" data-testid="day-view">
      <div className="flex items-center justify-between gap-2">
        <Button variant="outline" size="icon" aria-label={tvc("vc.cal.prev", {}, lang)} onClick={() => setDay(addDays(day, -1))}><ChevronLeft aria-hidden /></Button>
        <h2 className="font-heading text-xl text-ink" aria-live="polite" data-testid="day-title">{istDayLabel(day, lang)}</h2>
        <Button variant="outline" size="icon" aria-label={tvc("vc.cal.next", {}, lang)} onClick={() => setDay(addDays(day, 1))}><ChevronRight aria-hidden /></Button>
      </div>
      <div className="flex gap-1 overflow-x-auto pb-1" role="group" aria-label={tvc("vc.cal.title", {}, lang)}>
        {chips.map((d) => (
          <button key={d} type="button" aria-pressed={d === day} onClick={() => setDay(d)} className={cn("min-h-11 shrink-0 rounded-xl border px-3 text-sm", d === day ? "border-primary bg-primary text-primary-foreground" : "bg-card")}>
            {d === today ? tvc("vc.cal.today", {}, lang) : istDayLabel(d, lang)}
          </button>
        ))}
      </div>
      {message && <Message kind={message.kind}>{message.text}</Message>}
      {closed && <Message kind="error">{tvc("vc.cal.closedNote", {}, lang)}</Message>}

      <Section title={tvc("vc.cal.bookings", {}, lang)} id="vc-day-bookings">
        {!bookings && <LoadingState rows={2} />}
        {bookings && list.length === 0 && <p className="text-muted-foreground">{tvc("vc.cal.none", {}, lang)}</p>}
        <ul className="space-y-3">
          {list.map((b) => <BookingRow key={b.id} pid={pid} b={b} lang={lang} onChanged={(m) => { if (m) setMessage({ kind: "ok", text: m }); reload(); }} />)}
        </ul>
      </Section>

      <Section title={tvc("vc.cal.occupancy", {}, lang)} id="vc-day-slots">
        {slots.data && daySlots.length === 0 && <p className="text-muted-foreground">{tvc("vc.cal.noSlots", {}, lang)}</p>}
        <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3" data-testid="occupancy">
          {daySlots.map((s) => (
            <li key={s.start} className={cn("rounded-xl border p-2 text-sm", s.held >= s.capacity ? "bg-secondary" : "bg-card")}>
              <span className="font-medium tabular-nums">{istTime(s.start, lang)}</span>
              <span className="block text-muted-foreground">{tvc("vc.cal.held", { held: s.held, cap: s.capacity }, lang)}</span>
            </li>
          ))}
        </ul>
      </Section>

      <Button variant="outline" className={TAP} onClick={() => void toggleClosed()}>{closed ? tvc("vc.cal.reopenDay", {}, lang) : tvc("vc.cal.closeDay", {}, lang)}</Button>
    </div>
  );
}
