"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { LoadingState } from "@/components/medical/states";
import type { Lang } from "@/domain/case-report";
import { useUiLang } from "@/features/family/language";
import { visitClinicApi } from "@/lib/api/visit-clinic";
import { useQuery } from "@/lib/use-query";
import { errorKey } from "@/components/clinic-v2/parts";
import { tvc } from "@/i18n/visit-clinic-text";

const input = "block h-11 w-full rounded-xl border bg-card px-3 text-base";

/** Share of requests the clinic answered within 24 hours, rounded; a count of events, not a quality score. */
export function answerRate(requests: number, answered: number): number | null {
  return requests > 0 ? Math.round((answered / requests) * 100) : null;
}

/**
 * The owner's booking-health view (GET /admin/visit/booking-health): per clinic, busiest first, counts only. It is not a
 * ranking: rows are sorted by volume by the server and there is no score, no badge and no comparison text.
 */
export function BookingHealthPanel({ lang: forced }: { lang?: Lang }) {
  const ui = useUiLang();
  const lang = forced ?? ui;
  const [days, setDays] = useState(30);
  const health = useQuery(`vc-health:${days}`, () => visitClinicApi.adminBookingHealth(days));
  return (
    <section className="space-y-3" aria-label={tvc("vc.ad.title", {}, lang)} data-testid="booking-health">
      <h2 className="font-heading text-lg text-ink">{tvc("vc.ad.title", {}, lang)}</h2>
      <p className="text-sm text-muted-foreground">{tvc("vc.ad.intro", {}, lang)}</p>
      <div className="flex gap-2" role="group" aria-label={tvc("vc.ad.days", { n: days }, lang)}>
        {[7, 30, 90].map((n) => (
          <Button key={n} variant={n === days ? "default" : "outline"} className="min-h-11" aria-pressed={n === days} onClick={() => setDays(n)}>
            {tvc("vc.ad.days", { n }, lang)}
          </Button>
        ))}
      </div>
      {!health.data && health.status !== "error" && <LoadingState rows={2} />}
      {health.status === "error" && !health.data && <p role="alert" className="text-destructive">{tvc("vc.err.load", {}, lang)}</p>}
      {health.data && health.data.clinics.length === 0 && <p className="text-muted-foreground">{tvc("vc.ad.none", {}, lang)}</p>}
      <ul className="space-y-2">
        {(health.data?.clinics ?? []).map((c) => {
          const rate = answerRate(c.requests, c.answeredWithin24h);
          return (
            <li key={c.partnerId} className="surface space-y-1 p-4" data-testid="health-row">
              <p className="text-lg font-medium">{c.clinicLabel}</p>
              <p className="text-base" data-testid="health-main">
                {tvc("vc.ad.requests", {}, lang)} {c.requests} · {tvc("vc.ad.answered", {}, lang)} {c.answeredWithin24h} · {tvc("vc.ad.unanswered", {}, lang)} {c.unanswered}
                {rate !== null && <> · {tvc("vc.ad.answerRate", { pct: rate }, lang)}</>}
              </p>
              <p className="text-sm text-muted-foreground">
                {tvc("vc.ad.confirmed", {}, lang)} {c.confirmed} · {tvc("vc.ad.declined", {}, lang)} {c.declined} · {tvc("vc.ad.cancelled", {}, lang)} {c.cancelled} · {tvc("vc.ad.expired", {}, lang)} {c.expired} · {tvc("vc.ad.completed", {}, lang)} {c.completed} · {tvc("vc.ad.noShow", {}, lang)} {c.noShow}
              </p>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** Owner buttons for the two admin calls that had no screen: give an existing account access, and set the plan. */
export function PartnerOwnerTools({ partnerId, label, lang: forced }: { partnerId: string; label: string; lang?: Lang }) {
  const ui = useUiLang();
  const lang = forced ?? ui;
  const [email, setEmail] = useState("");
  const [tier, setTier] = useState<"solo_doctor" | "clinic" | "hospital">("clinic");
  const [price, setPrice] = useState("");
  const [status, setStatus] = useState<"active" | "cancelled">("active");
  const [note, setNote] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const run = async (fn: () => Promise<void>, okKey: string) => {
    setNote(null);
    try {
      await fn();
      setNote({ kind: "ok", text: tvc(okKey, {}, lang) });
    } catch (e) {
      setNote({ kind: "error", text: tvc(errorKey(e), {}, lang) });
    }
  };
  const priceOk = /^\d{1,6}$/.test(price.trim());
  return (
    <details className="rounded-xl border p-3" data-testid="owner-tools">
      <summary className="min-h-11 cursor-pointer py-2 font-medium">{tvc("vc.ad.tools", { clinic: label }, lang)}</summary>
      <div className="space-y-4 pt-2">
        <div className="space-y-1">
          <label htmlFor={`am-${partnerId}`} className="text-sm font-medium">{tvc("vc.ad.addMember", {}, lang)}</label>
          <input id={`am-${partnerId}`} type="email" value={email} onChange={(e) => setEmail(e.target.value)} className={input} />
          <Button className="min-h-11" disabled={!email.includes("@")} onClick={() => void run(() => visitClinicApi.adminAddMember(partnerId, email), "vc.ad.memberAdded")}>{tvc("vc.ad.addMemberBtn", {}, lang)}</Button>
        </div>
        <div className="space-y-2">
          <p className="text-sm font-medium">{tvc("vc.ad.plan", {}, lang)}</p>
          <label htmlFor={`tier-${partnerId}`} className="block text-sm">{tvc("vc.ad.tier", {}, lang)}</label>
          <select id={`tier-${partnerId}`} value={tier} onChange={(e) => setTier(e.target.value as typeof tier)} className={input}>
            {(["solo_doctor", "clinic", "hospital"] as const).map((t) => <option key={t} value={t}>{tvc(`vc.ad.tier.${t}`, {}, lang)}</option>)}
          </select>
          <label htmlFor={`price-${partnerId}`} className="block text-sm">{tvc("vc.ad.price", {}, lang)}</label>
          <input id={`price-${partnerId}`} inputMode="numeric" value={price} onChange={(e) => setPrice(e.target.value)} className={input} />
          <label htmlFor={`st-${partnerId}`} className="block text-sm">{tvc("vc.ad.status", {}, lang)}</label>
          <select id={`st-${partnerId}`} value={status} onChange={(e) => setStatus(e.target.value as typeof status)} className={input}>
            {(["active", "cancelled"] as const).map((s) => <option key={s} value={s}>{tvc(`vc.ad.status.${s}`, {}, lang)}</option>)}
          </select>
          <p className="text-sm text-muted-foreground">{tvc("vc.ad.planNote", {}, lang)}</p>
          <Button className="min-h-11" disabled={!priceOk} onClick={() => void run(() => visitClinicApi.adminSetPlan(partnerId, { subscriptionTier: tier, monthlyPriceInr: Number(price), subscriptionStatus: status }), "vc.ad.planSet")}>{tvc("vc.ad.setPlan", {}, lang)}</Button>
        </div>
        {note && <p role={note.kind === "error" ? "alert" : "status"} className={note.kind === "error" ? "text-sm text-destructive" : "text-sm text-muted-foreground"}>{note.text}</p>}
      </div>
    </details>
  );
}
