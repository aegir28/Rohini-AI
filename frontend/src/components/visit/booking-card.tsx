"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { CalendarPlus, Check, Clock, Navigation, Phone, X } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import type { Lang } from "@/domain/case-report";
import type { VisitBooking } from "@/domain/visit-patient";
import { buildIcs, dateLabel, downloadIcs, whenLabel } from "@/features/visit/time";
import { tvp } from "@/i18n/visit-patient-text";
import { visitApi } from "@/lib/api/visit-patient";
import { cn } from "@/lib/utils";

const linkBtn = "inline-flex min-h-11 items-center gap-2 rounded-full border px-4 text-base font-medium transition-colors hover:bg-foreground/5 focus-visible:outline-2 focus-visible:outline-ring";

/** Where to send someone to choose another doctor (the booking flow, which keeps the finished case in the session). */
export const CHOOSE_ANOTHER_HREF = "/book/";

/** Directions search the clinic's own address when its profile has one, else its name. */
export function directionsHref(clinicLabel: string, address?: string): string {
  const query = address ? `${clinicLabel}, ${address}` : clinicLabel;
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`;
}

/** "Change time": opens the slot picker on the SAME clinic for this booking (one step, no cancel first). */
export const rescheduleHref = (bookingId: string) => `/book/?reschedule=${encodeURIComponent(bookingId)}`;

function Ask({ text, yes, no, onYes, onNo, busy }: { text: string; yes: string; no: string; onYes: () => void; onNo: () => void; busy: boolean }) {
  return (
    <div className="space-y-2 rounded-xl border bg-background p-3" role="group" aria-label={text} data-testid="confirm-ask">
      <p className="text-base">{text}</p>
      <div className="flex flex-wrap gap-2">
        <Button size="lg" variant="destructive" disabled={busy} onClick={onYes} className="min-h-11">{yes}</Button>
        <Button size="lg" variant="outline" disabled={busy} onClick={onNo} className="min-h-11">{no}</Button>
      </div>
    </div>
  );
}

/**
 * One booking, in the state it is in. Waiting: one-tap cancel (with a confirm), when the request ends by itself, what
 * happens next. Proposed: accept or decline in one tap. Confirmed: date, time, clinic, calendar, directions, change or
 * cancel. Declined, expired, cancelled: a plain friendly line and "Choose another doctor". The clinic's own words (`reply`)
 * are shown as text only.
 */
export function BookingCard({ booking: b, lang, highlight }: { booking: VisitBooking; lang: Lang; highlight?: boolean }) {
  const router = useRouter();
  const [ask, setAsk] = useState<"cancel" | "change" | null>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const clinic = b.clinicLabel;

  const run = async (fn: () => Promise<void>, after?: () => void) => {
    setBusy(true);
    setFailed(false);
    try {
      await fn();
      setAsk(null);
      after?.();
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  const tone =
    b.status === "confirmed" || b.status === "completed" ? "border-l-ok" : b.status === "requested" || b.status === "proposed_other_time" ? "border-l-primary" : "border-l-border";
  const when = whenLabel(b.slotStart, lang);
  let title = "";
  switch (b.status) {
    case "requested": title = tvp("bk.waiting.title", {}, lang); break;
    case "proposed_other_time": title = tvp("bk.proposed.title", { clinic }, lang); break;
    case "confirmed": title = tvp("bk.confirmed.title", {}, lang); break;
    case "declined": title = tvp("bk.declined.title", {}, lang); break;
    case "expired": title = tvp("bk.expired.title", {}, lang); break;
    case "cancelled_by_patient": title = tvp("bk.cancelledMine.title", {}, lang); break;
    case "cancelled_by_clinic": title = tvp("bk.cancelledClinic.title", {}, lang); break;
    case "completed": title = tvp("bk.completed.title", {}, lang); break;
    case "no_show": title = tvp("bk.noShow.title", {}, lang); break;
  }
  const ended = ["declined", "expired", "cancelled_by_patient", "cancelled_by_clinic"].includes(b.status);
  const chooseAnother = (
    <Link href={CHOOSE_ANOTHER_HREF} className={cn(buttonVariants({ size: "lg" }), "min-h-11")} data-testid="choose-another">
      {tvp("bk.chooseDoctor", {}, lang)}
    </Link>
  );

  return (
    <li
      className={cn("surface space-y-3 border-l-[3px] p-4", tone, highlight && "ring-2 ring-primary/40")}
      data-testid="booking-card"
      data-status={b.status}
      aria-label={`${clinic}: ${title}`}
    >
      <div className="space-y-1">
        <p className="flex items-center gap-2 text-lg font-medium text-ink">
          {b.status === "confirmed" || b.status === "completed" ? <Check aria-hidden className="size-5 text-ok" /> : b.status === "requested" || b.status === "proposed_other_time" ? <Clock aria-hidden className="size-5 text-primary" /> : <X aria-hidden className="size-5 text-muted-foreground" />}
          <span data-testid="booking-title">{title}</span>
        </p>
        <p className="text-base">{clinic}</p>
        {b.status === "confirmed" && b.clinicAddress && <p className="text-base text-muted-foreground" data-testid="booking-address">{b.clinicAddress}</p>}
        <p className="text-base" data-testid="booking-when">{when}</p>
      </div>

      {b.status === "requested" && (
        <>
          <p className="text-sm text-muted-foreground" data-testid="booking-by">{tvp("bk.waiting.by", { clinic, by: whenLabel(b.expiresAt, lang) }, lang)}</p>
          <p className="text-sm text-muted-foreground">{tvp("bk.waiting.next", {}, lang)}</p>
          {ask === "cancel" ? (
            <Ask text={tvp("bk.cancelAsk", {}, lang)} yes={tvp("bk.cancelYes", {}, lang)} no={tvp("bk.cancelNo", {}, lang)} busy={busy} onYes={() => void run(() => visitApi.cancelBooking(b.id))} onNo={() => setAsk(null)} />
          ) : (
            <div className="flex flex-wrap gap-2">
              {b.clinicCode && (
                <Link href={rescheduleHref(b.id)} className={cn(buttonVariants({ variant: "outline", size: "lg" }), "min-h-11")} data-testid="change-time">{tvp("bk.change", {}, lang)}</Link>
              )}
              <Button variant="outline" size="lg" className="min-h-11" onClick={() => setAsk("cancel")} data-testid="cancel-request">{tvp("bk.cancel", {}, lang)}</Button>
            </div>
          )}
        </>
      )}

      {b.status === "proposed_other_time" && (
        <>
          {b.requestedStart && <p className="text-sm text-muted-foreground">{tvp("bk.proposed.was", { when: whenLabel(b.requestedStart, lang) }, lang)}</p>}
          <p className="text-sm text-muted-foreground">{tvp("bk.proposed.by", { by: whenLabel(b.expiresAt, lang) }, lang)}</p>
          <div className="flex flex-wrap gap-2">
            <Button size="lg" className="min-h-11" disabled={busy} onClick={() => void run(() => visitApi.respondToProposal(b.id, true))} data-testid="accept-proposal">{tvp("bk.proposed.accept", {}, lang)}</Button>
            <Button size="lg" variant="outline" className="min-h-11" disabled={busy} onClick={() => void run(() => visitApi.respondToProposal(b.id, false))} data-testid="decline-proposal">{tvp("bk.proposed.decline", {}, lang)}</Button>
          </div>
        </>
      )}

      {b.status === "confirmed" && (
        <>
          <p className="text-sm text-muted-foreground">{tvp("bk.confirmed.body", { clinic }, lang)}</p>
          <div className="flex flex-wrap gap-2">
            <button type="button" className={linkBtn} onClick={() => downloadIcs(buildIcs({ ...b, address: b.clinicAddress }, lang))} data-testid="add-to-calendar">
              <CalendarPlus aria-hidden className="size-4" /> {tvp("bk.calendar", {}, lang)}
            </button>
            <a href={directionsHref(clinic, b.clinicAddress)} target="_blank" rel="noreferrer" className={linkBtn} data-testid="directions">
              <Navigation aria-hidden className="size-4" /> {tvp("bk.directions", {}, lang)}
            </a>
            {b.clinicPhone && (
              <a href={`tel:${b.clinicPhone.replace(/[^+\d]/g, "")}`} className={linkBtn}>
                <Phone aria-hidden className="size-4" /> {tvp("bk.call", {}, lang)}
              </a>
            )}
          </div>
          {ask === "cancel" || ask === "change" ? (
            <Ask
              text={tvp(ask === "cancel" ? "bk.cancelAsk" : "bk.changeAsk", {}, lang)}
              yes={tvp(ask === "cancel" ? "bk.cancelYes" : "bk.changeYes", {}, lang)}
              no={tvp("bk.cancelNo", {}, lang)}
              busy={busy}
              onYes={() => void run(() => visitApi.cancelBooking(b.id), ask === "change" ? () => router.push(CHOOSE_ANOTHER_HREF) : undefined)}
              onNo={() => setAsk(null)}
            />
          ) : (
            <div className="flex flex-wrap gap-2">
              {b.clinicCode ? (
                <Link href={rescheduleHref(b.id)} className={cn(buttonVariants({ variant: "outline", size: "lg" }), "min-h-11")} data-testid="change-time">{tvp("bk.change", {}, lang)}</Link>
              ) : (
                <Button variant="outline" size="lg" className="min-h-11" onClick={() => setAsk("change")} data-testid="change-time">{tvp("bk.change", {}, lang)}</Button>
              )}
              <Button variant="outline" size="lg" className="min-h-11" onClick={() => setAsk("cancel")} data-testid="cancel-appointment">{tvp("bk.cancelAppt", {}, lang)}</Button>
            </div>
          )}
        </>
      )}

      {b.status === "declined" && <p className="text-base">{tvp("bk.declined.body", {}, lang)}</p>}
      {b.status === "expired" && <p className="text-base">{tvp("bk.expired.body", {}, lang)}</p>}
      {(b.status === "cancelled_by_patient" || b.status === "cancelled_by_clinic") && <p className="text-base">{tvp("bk.ended.body", {}, lang)}</p>}
      {ended && chooseAnother}

      {b.reply && <p className="text-sm text-muted-foreground" data-testid="booking-reply">{tvp("bk.reply", { reply: b.reply }, lang)}</p>}
      {b.shareActive && b.shareExpiresAt && <p className="text-sm text-muted-foreground">{tvp("bk.shareUntil", { date: dateLabel(b.shareExpiresAt, lang) }, lang)}</p>}
      {failed && <p role="alert" className="text-sm text-destructive">{tvp("bk.fail", {}, lang)}</p>}
    </li>
  );
}
