"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ChevronLeft } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ErrorState, LoadingState } from "@/components/medical/states";
import type { Lang } from "@/domain/case-report";
import { useUiLang } from "@/features/family/language";
import { useMyBookings } from "@/features/visit/hooks";
import { whenLabel } from "@/features/visit/time";
import { tvp } from "@/i18n/visit-patient-text";
import { ApiError } from "@/lib/api/http/client";
import { visitApi } from "@/lib/api/visit-patient";
import { useQuery } from "@/lib/use-query";
import { BookingCard } from "./booking-card";
import { SlotPicker } from "./slot-picker";

const back = (lang: Lang) => (
  <Link href="/appointments/" className="inline-flex min-h-11 items-center gap-1 text-base font-medium text-primary" data-testid="back-to-bookings">
    <ChevronLeft aria-hidden className="size-5" /> {tvp("rs.back", {}, lang)}
  </Link>
);

/**
 * "Change time" for a waiting or confirmed booking: the SAME clinic, a new time, one step. The clinic is taken from the
 * booking (its code rides on it), so there is no doctor list. The next free time is preselected: Change time, then "Ask
 * for this time" is two taps. The new time is a request the clinic decides again, and the screen says so.
 */
export function RescheduleFlow({ bookingId }: { bookingId: string }) {
  const lang = useUiLang();
  const mine = useMyBookings();
  const booking = mine.data?.find((b) => b.id === bookingId);
  const code = booking?.clinicCode;
  const movable = booking && (booking.status === "requested" || booking.status === "confirmed") && Boolean(code);
  const slots = useQuery(`visit-slots:${code ?? "none"}`, () => visitApi.getSlots(code as string, 14), { enabled: Boolean(movable) });
  const [picked, setPicked] = useState<string | null>(null);
  const [state, setState] = useState<"idle" | "sending" | "taken" | "error" | "done">("idle");
  const headingRef = useRef<HTMLHeadingElement>(null);
  const sent = state === "done";
  const found = Boolean(booking);
  useEffect(() => headingRef.current?.focus(), [sent, found]);

  if (mine.status === "loading" && !mine.data) return <LoadingState label={tvp("common.loading", {}, lang)} rows={2} />;
  if (mine.status === "error" && !mine.data) return <ErrorState body={tvp("bk.fail", {}, lang)} onRetry={mine.reload} />;

  if (state === "done" && booking) {
    return (
      <div className="space-y-4" data-testid="reschedule-sent">
        <div className="surface space-y-1 border-l-[3px] border-l-ok p-5" role="status">
          <h2 ref={headingRef} tabIndex={-1} className="font-heading text-2xl text-ink outline-none" data-testid="time-requested">{tvp("rs.sentTitle", {}, lang)}</h2>
          <p>{tvp("rs.sentBody", { clinic: booking.clinicLabel }, lang)}</p>
        </div>
        <ul><BookingCard booking={booking} lang={lang} /></ul>
        <Link href="/appointments/" className="inline-flex min-h-12 items-center text-base font-medium text-primary underline underline-offset-4">{tvp("send.mine", {}, lang)}</Link>
      </div>
    );
  }

  if (!booking || !movable) {
    return (
      <div className="space-y-4" data-testid="reschedule-none">
        {back(lang)}
        <p className="text-base">{tvp("rs.cannot", {}, lang)}</p>
        <Link href="/book/" className="inline-flex min-h-12 items-center text-base font-medium text-primary underline underline-offset-4">{tvp("bk.chooseDoctor", {}, lang)}</Link>
      </div>
    );
  }

  const list = slots.data ?? [];
  const slot = picked && list.some((s) => s.start === picked) ? picked : (list[0]?.start ?? null);

  const send = async () => {
    if (!slot) return;
    setState("sending");
    try {
      await visitApi.rescheduleBooking(booking.id, slot);
      setState("done");
    } catch (e) {
      if (e instanceof ApiError && e.details.reason === "slot_unavailable") {
        setPicked(null);
        slots.reload();
        setState("taken");
      } else setState("error");
    }
  };

  return (
    <div className="space-y-4" data-testid="reschedule-step">
      {back(lang)}
      <header className="space-y-1">
        <h2 ref={headingRef} tabIndex={-1} className="font-heading text-2xl text-ink outline-none">{tvp("rs.title", {}, lang)}</h2>
        <p className="text-lg font-medium text-ink">{booking.clinicLabel}</p>
        <p className="text-muted-foreground" data-testid="reschedule-current">{tvp("rs.current", { when: whenLabel(booking.slotStart, lang) }, lang)}</p>
      </header>
      {slots.status === "loading" && !slots.data ? (
        <LoadingState label={tvp("common.loading", {}, lang)} rows={2} />
      ) : (
        <section className="space-y-2" aria-label={tvp("slot.title", {}, lang)}>
          <h3 className="text-lg font-medium text-ink">{tvp("slot.title", {}, lang)}</h3>
          <SlotPicker slots={list} value={slot} onChange={(s) => { setPicked(s); if (state === "taken") setState("idle"); }} lang={lang} />
        </section>
      )}
      <p className="text-sm text-muted-foreground" data-testid="reschedule-note">{tvp(booking.status === "confirmed" ? "rs.noteConfirmed" : "rs.noteWaiting", {}, lang)}</p>
      {(state === "taken" || state === "error") && (
        <p role="alert" className="text-base text-destructive" data-testid="reschedule-error">{tvp(state === "taken" ? "send.err.taken" : "send.err.generic", {}, lang)}</p>
      )}
      <Button size="lg" className="h-14 w-full rounded-2xl text-base" disabled={!slot || state === "sending"} onClick={() => void send()} data-testid="reschedule-send">
        {state === "sending" ? tvp("send.sending", {}, lang) : tvp("rs.button", {}, lang)}
      </Button>
      <p className="text-center text-sm text-muted-foreground">{tvp("consent.notDoctor", {}, lang)}</p>
    </div>
  );
}
