"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { CalendarCheck, MapPin, Navigation, Phone } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState, LoadingState } from "@/components/medical/states";
import type { NearbyPartner, ReportReason } from "@/domain/partners";
import { api } from "@/lib/api";
import { useQuery } from "@/lib/use-query";
import { tap } from "@/i18n/appointments-text";
import { tn } from "@/i18n/nearby-text";
import { useUiLang } from "@/features/family/language";
import { cn } from "@/lib/utils";

// A sensible India-wide default when location is off or denied, so the feature still shows something useful
// rather than an empty screen (the same choice food-delivery apps make).
const FALLBACK = { lat: 12.9716, lng: 77.5946 };

type Coords = { lat: number; lng: number };

function distanceLabel(km: number, lang: ReturnType<typeof useUiLang>): string {
  const rounded = km < 10 ? Math.round(km * 10) / 10 : Math.round(km);
  return tn("nearby.distance", { km: rounded }, lang);
}

const REASONS: ReportReason[] = ["no_answer", "wrong_info", "closed", "other"];

/** A quiet way to tell us a listing is wrong. Three different accounts hide a listing until it has been checked. */
function ReportControl({ partnerId, lang }: { partnerId: string; lang: ReturnType<typeof useUiLang> }) {
  const [state, setState] = useState<"idle" | "asking" | "sent">("idle");
  const send = (reason: ReportReason) => {
    setState("sent");
    void api.reportPartner(partnerId, reason).catch(() => undefined);
  };
  if (state === "sent") return <p className="text-sm text-muted-foreground" role="status">{tn("nearby.reported", {}, lang)}</p>;
  if (state === "idle") {
    return (
      <button type="button" onClick={() => setState("asking")} className="text-sm text-muted-foreground underline-offset-2 hover:underline">
        {tn("nearby.report", {}, lang)}
      </button>
    );
  }
  return (
    <div className="space-y-1.5" data-testid="report-reasons">
      <p className="text-sm text-muted-foreground">{tn("nearby.reportAsk", {}, lang)}</p>
      <div className="flex flex-wrap gap-2">
        {REASONS.map((r) => (
          <button
            key={r}
            type="button"
            onClick={() => send(r)}
            className="inline-flex h-8 items-center rounded-full border px-3 text-sm transition-colors hover:bg-foreground/5"
          >
            {tn(`nearby.reason.${r}`, {}, lang)}
          </button>
        ))}
      </div>
    </div>
  );
}

/** The link to the request form: the clinic code, its phone (so the form can say Call when nothing is open), and a case when one was chosen. */
export function requestHref(partner: Pick<NearbyPartner, "code" | "phone">, pick?: { caseId: string; runId: string }): string {
  const q = new URLSearchParams({ code: partner.code });
  const phone = partner.phone?.replace(/[^+\d]/g, "");
  if (phone) q.set("phone", phone);
  if (pick) {
    q.set("case", pick.caseId);
    q.set("run", pick.runId);
  }
  return `/appointment/?${q.toString()}`;
}

function PartnerCard({ partner, lang, pick }: { partner: NearbyPartner; lang: ReturnType<typeof useUiLang>; pick?: { caseId: string; runId: string } }) {
  const lead = (action: "called" | "directions" | "booked") => {
    void api.recordPartnerLead(partner.id, action).catch(() => undefined);
  };
  const mapsUrl = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(partner.label)}`;
  return (
    <li className="surface space-y-2 p-4" data-testid="nearby-partner-card">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="flex flex-wrap items-center gap-2 font-medium">
            <span className="truncate">{partner.label}</span>
            {partner.featured && (
              <span className="rounded-full bg-primary px-2 py-0.5 text-xs font-bold text-primary-foreground">
                {tn("nearby.featured", {}, lang)}
              </span>
            )}
          </p>
          <p className="text-sm text-muted-foreground">
            {tn(`nearby.kind.${partner.kind}`, {}, lang)}
            {partner.specialty && ` · ${partner.specialty}`}
            {partner.city && ` · ${partner.city}`}
          </p>
        </div>
        <span className="shrink-0 text-sm text-muted-foreground">{distanceLabel(partner.distanceKm, lang)}</span>
      </div>
      <div className="flex flex-wrap gap-2">
        <Link
          href={requestHref(partner, pick)}
          onClick={() => lead("booked")}
          data-testid="request-appointment-link"
          className="inline-flex h-9 items-center gap-2 rounded-full bg-primary px-4 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90"
        >
          <CalendarCheck aria-hidden className="size-4" /> {tap("appt.request", {}, lang)}
        </Link>
        {partner.phone && (
          <a
            href={`tel:${partner.phone.replace(/[^+\d]/g, "")}`}
            onClick={() => lead("called")}
            className={cn("inline-flex h-9 items-center gap-2 rounded-full border px-4 text-sm font-medium transition-colors hover:bg-foreground/5")}
          >
            <Phone aria-hidden className="size-4" /> {tn("nearby.call", {}, lang)}
          </a>
        )}
        <a
          href={mapsUrl}
          target="_blank"
          rel="noreferrer"
          onClick={() => lead("directions")}
          className="inline-flex h-9 items-center gap-2 rounded-full border px-4 text-sm font-medium transition-colors hover:bg-foreground/5"
        >
          <Navigation aria-hidden className="size-4" /> {tn("nearby.directions", {}, lang)}
        </a>
        {partner.bookingUrl && (
          <a
            href={partner.bookingUrl}
            target="_blank"
            rel="noreferrer"
            onClick={() => lead("booked")}
            className="inline-flex h-9 items-center gap-2 rounded-full bg-primary px-4 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90"
          >
            {tn("nearby.book", {}, lang)}
          </a>
        )}
      </div>
      <ReportControl partnerId={partner.id} lang={lang} />
    </li>
  );
}

/**
 * "Find care near you": an opt-in location prompt, then a distance-sorted list of tied-up hospitals, clinics
 * and labs, featured ones first. Nothing here touches a model (a plain nearest-match lookup), and the
 * location is sent to our server only to sort this one list, and is not saved to the account.
 */
export function NearbyCare({ pick }: { pick?: { caseId: string; runId: string } } = {}) {
  const lang = useUiLang();
  const [coords, setCoords] = useState<Coords | null>(null);
  const [usingFallback, setUsingFallback] = useState(false);
  const locating = useRef(false);

  const result = useQuery(
    coords ? `nearby:${coords.lat.toFixed(3)}:${coords.lng.toFixed(3)}` : "nearby:none",
    () => api.getNearbyPartners(coords!.lat, coords!.lng),
    { enabled: coords !== null },
  );

  const viewedRef = useRef(new Set<string>());
  useEffect(() => {
    for (const p of result.data ?? []) {
      if (viewedRef.current.has(p.id)) continue;
      viewedRef.current.add(p.id);
      void api.recordPartnerLead(p.id, "viewed").catch(() => undefined);
    }
  }, [result.data]);

  const allow = () => {
    if (locating.current) return;
    locating.current = true;
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setUsingFallback(true);
      setCoords(FALLBACK);
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => setCoords({ lat: pos.coords.latitude, lng: pos.coords.longitude }),
      () => {
        setUsingFallback(true);
        setCoords(FALLBACK);
      },
      { timeout: 8000 },
    );
  };

  // Arriving from the first-run prompt: the person already said yes, so ask the phone for location straight away.
  useEffect(() => {
    if (typeof window !== "undefined" && new URLSearchParams(window.location.search).get("locate") === "1") allow();
  }, []);

  if (coords === null) {
    return (
      <div className="surface flex flex-col items-center gap-3 p-6 text-center" data-testid="nearby-prompt">
        <span className="grid size-12 place-items-center rounded-full bg-secondary text-secondary-foreground">
          <MapPin aria-hidden className="size-6" />
        </span>
        <p className="max-w-sm text-muted-foreground">{tn("nearby.allowBody", {}, lang)}</p>
        <Button size="lg" onClick={allow}>
          {tn("nearby.allow", {}, lang)}
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {usingFallback && <p className="text-sm text-muted-foreground">{tn("nearby.denied", {}, lang)}</p>}
      {result.status === "loading" && <LoadingState label={tn("nearby.loading", {}, lang)} rows={3} />}
      {result.status === "success" && (result.data?.length ?? 0) === 0 && (
        <EmptyState icon={MapPin} title={tn("nearby.empty", {}, lang)} />
      )}
      {result.status === "success" && (result.data?.length ?? 0) > 0 && (
        <ul className="space-y-2">
          {(result.data ?? []).map((p) => (
            <PartnerCard key={p.id} partner={p} lang={lang} pick={pick} />
          ))}
        </ul>
      )}
    </div>
  );
}
