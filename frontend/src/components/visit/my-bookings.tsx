"use client";

import Link from "next/link";
import { CalendarCheck } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingState } from "@/components/medical/states";
import type { VisitBooking } from "@/domain/visit-patient";
import { useUiLang } from "@/features/family/language";
import { useMyBookings } from "@/features/visit/hooks";
import { tvp } from "@/i18n/visit-patient-text";
import { cn } from "@/lib/utils";
import { BookingCard, CHOOSE_ANOTHER_HREF } from "./booking-card";

const LIVE = new Set(["requested", "proposed_other_time", "confirmed"]);

/** Waiting, proposed and upcoming first (the one a notice opened, on top), then the rest, each group by time. */
export function orderBookings(items: VisitBooking[], focusId?: string | null): VisitBooking[] {
  const rank = (b: VisitBooking) => (b.id === focusId ? 0 : LIVE.has(b.status) ? 1 : 2);
  return [...items].sort((a, b) => rank(a) - rank(b) || (rank(a) === 2 ? b.slotStart.localeCompare(a.slotStart) : a.slotStart.localeCompare(b.slotStart)));
}

/** The patient's bookings on the new API. Refreshes when the app comes back to the front and about every 60 seconds. */
export function MyBookings({ focusId }: { focusId?: string | null }) {
  const lang = useUiLang();
  const q = useMyBookings();
  if (q.status === "loading" && !q.data) return <LoadingState label={tvp("common.loading", {}, lang)} rows={2} />;
  if (q.status === "error" && !q.data) return <ErrorState body={tvp("bk.error", {}, lang)} onRetry={q.reload} />;
  const items = orderBookings(q.data ?? [], focusId);
  return (
    <div className="space-y-4" data-testid="my-bookings">
      {items.length === 0 ? <EmptyState icon={CalendarCheck} title={tvp("bk.empty", {}, lang)} /> : (
        <ul className="space-y-3">
          {items.map((b) => <BookingCard key={b.id} booking={b} lang={lang} highlight={b.id === focusId} />)}
        </ul>
      )}
      <Link href={CHOOSE_ANOTHER_HREF} className={cn(buttonVariants({ variant: "outline", size: "lg" }), "min-h-11")} data-testid="book-new">
        {tvp("bk.chooseDoctor", {}, lang)}
      </Link>
    </div>
  );
}
