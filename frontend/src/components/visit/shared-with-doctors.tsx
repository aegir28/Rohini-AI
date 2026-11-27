"use client";

import { useState } from "react";
import { ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingState } from "@/components/medical/states";
import type { VisitBooking, VisitShare } from "@/domain/visit-patient";
import { useUiLang } from "@/features/family/language";
import { useMyBookings, useShares } from "@/features/visit/hooks";
import { dateLabel } from "@/features/visit/time";
import { tvp } from "@/i18n/visit-patient-text";
import { visitApi } from "@/lib/api/visit-patient";
import { cn } from "@/lib/utils";

/** "Shared with doctors" (Settings): each clinic that can see something you sent, what, until when, and Stop sharing. */
export function SharedWithDoctors() {
  const lang = useUiLang();
  const shares = useShares();
  const bookings = useMyBookings();
  const [asking, setAsking] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<"done" | "doneCancelled" | "fail" | null>(null);

  if (shares.status === "loading" && !shares.data) return <LoadingState label={tvp("common.loading", {}, lang)} rows={2} />;
  if (shares.status === "error" && !shares.data) return <ErrorState body={tvp("sh.error", {}, lang)} onRetry={shares.reload} />;

  const byBooking = new Map<string, VisitBooking>((bookings.data ?? []).map((b) => [b.id, b]));
  const items = [...(shares.data ?? [])].sort((a, b) => Number(b.active) - Number(a.active) || b.createdAt.localeCompare(a.createdAt));

  const stop = async (s: VisitShare) => {
    setBusy(true);
    setNote(null);
    try {
      const r = await visitApi.revokeShare(s.linkId);
      setNote(r.bookingCancelled ? "doneCancelled" : "done");
      setAsking(null);
    } catch {
      setNote("fail");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-3" data-testid="shared-with-doctors">
      <p className="text-muted-foreground">{tvp("sh.intro", {}, lang)}</p>
      {note && (
        <p role={note === "fail" ? "alert" : "status"} className={cn("text-base", note === "fail" && "text-destructive")} data-testid="share-note">
          {tvp(note === "fail" ? "sh.fail" : `sh.${note}`, {}, lang)}
        </p>
      )}
      {items.length === 0 ? (
        <EmptyState icon={ShieldCheck} title={tvp("sh.empty", {}, lang)} />
      ) : (
        <ul className="space-y-3">
          {items.map((s) => {
            const b = s.bookingId ? byBooking.get(s.bookingId) : undefined;
            // The share is the one-page brief; a booking also carries name, age and sex, and says whether the phone number was shared.
            const what = [tvp("sh.what.brief", {}, lang), ...(b ? [tvp("sh.what.name", {}, lang)] : []), ...(b?.shareContact ? [tvp("sh.what.phone", {}, lang)] : [])].join(", ");
            const status = s.active ? tvp("sh.until", { date: dateLabel(s.expiresAt, lang) }, lang) : tvp(s.revokedAt ? "sh.stopped" : "sh.ended", {}, lang);
            return (
              <li key={s.linkId} className="surface space-y-2 p-4" data-testid="share-row" data-active={s.active}>
                <p className="text-lg font-medium text-ink">{s.clinicLabel}</p>
                <p className="text-base">{tvp("sh.what", { what }, lang)}</p>
                <p className="text-sm text-muted-foreground">{status}</p>
                <p className="text-sm text-muted-foreground">{s.viewCount > 0 ? tvp("sh.opened", { n: s.viewCount }, lang) : tvp("sh.notOpened", {}, lang)}</p>
                {s.active &&
                  (asking === s.linkId ? (
                    <div className="space-y-2 rounded-xl border bg-background p-3" role="group" aria-label={tvp("sh.stopAsk", { clinic: s.clinicLabel }, lang)} data-testid="stop-confirm">
                      <p className="text-base">{tvp("sh.stopAsk", { clinic: s.clinicLabel }, lang)}</p>
                      <div className="flex flex-wrap gap-2">
                        <Button size="lg" variant="destructive" className="min-h-11" disabled={busy} onClick={() => void stop(s)} data-testid="stop-yes">{tvp("sh.stopYes", {}, lang)}</Button>
                        <Button size="lg" variant="outline" className="min-h-11" disabled={busy} onClick={() => setAsking(null)}>{tvp("sh.stopNo", {}, lang)}</Button>
                      </div>
                    </div>
                  ) : (
                    <Button size="lg" variant="outline" className="min-h-11" onClick={() => setAsking(s.linkId)} aria-label={`${tvp("sh.stop", {}, lang)}: ${s.clinicLabel}`} data-testid="stop-sharing">
                      {tvp("sh.stop", {}, lang)}
                    </Button>
                  ))}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
