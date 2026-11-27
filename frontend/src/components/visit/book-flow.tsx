"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { ChevronLeft, MapPin } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingState } from "@/components/medical/states";
import type { NearbyPartner } from "@/domain/partners";
import type { Person } from "@/domain/types";
import type { VisitSlot } from "@/domain/visit-patient";
import { useCases } from "@/features/case/hooks";
import { usePeople } from "@/features/family/hooks";
import { useUiLang } from "@/features/family/language";
import { useMyBookings } from "@/features/visit/hooks";
import { whenLabel } from "@/features/visit/time";
import { CITIES, tvp } from "@/i18n/visit-patient-text";
import { ApiError, api } from "@/lib/api";
import { visitApi } from "@/lib/api/visit-patient";
import { useQuery } from "@/lib/use-query";
import { VISIT_CONSENT_VERSION } from "@/lib/visit-flow";
import { BookingCard } from "./booking-card";
import { ConsentCard, DEFAULT_DAYS, type BriefState, type Who } from "./consent-card";
import { RescheduleFlow } from "./reschedule-flow";
import { SlotPicker } from "./slot-picker";

/** How many nearest clinics are asked for free times, and how many bookable ones are shown: a short list. */
const PROBE = 8;
const SHOW = 5;
const CITY_KEY = "rohini.visit.city.v1";
const CASE_KEY = "rohini.visit.lastCase.v1";

type Loc = { lat: number; lng: number; kind: "gps" | "city"; cityId?: string };
type Probe = VisitSlot[] | "none";

/** The finished case a booking started from. Kept for this session only, so "Choose another doctor" can carry it on. */
function readLastCase(): { caseId?: string; runId?: string } {
  try {
    const v = JSON.parse(window.sessionStorage.getItem(CASE_KEY) ?? "null") as { caseId?: string; runId?: string } | null;
    return v && typeof v.caseId === "string" && typeof v.runId === "string" ? v : {};
  } catch {
    return {};
  }
}
function saveLastCase(caseId?: string, runId?: string) {
  try {
    if (caseId && runId) window.sessionStorage.setItem(CASE_KEY, JSON.stringify({ caseId, runId }));
  } catch {
    /* a convenience only */
  }
}

function ageOf(p: Person, now = new Date()): number | null {
  if (typeof p.ageYears === "number") return p.ageYears;
  if (p.dateOfBirth && /^\d{4}-\d{2}-\d{2}$/.test(p.dateOfBirth)) {
    const [y, m, d] = p.dateOfBirth.split("-").map(Number);
    let a = now.getFullYear() - y;
    if (now.getMonth() + 1 < m || (now.getMonth() + 1 === m && now.getDate() < d)) a -= 1;
    return a >= 0 && a <= 120 ? a : null;
  }
  return null;
}
const SEX = { F: "female", M: "male", X: "other" } as const;

export function toWho(p: Person): Who {
  return { id: p.id, name: p.displayName, age: ageOf(p), sex: p.sex ? SEX[p.sex] : null, isSelf: p.isSelf };
}

/** The reason a refusal carries (`error.details.reason`), if any. */
function reasonOf(e: unknown): string | undefined {
  return e instanceof ApiError && typeof e.details.reason === "string" ? e.details.reason : undefined;
}

type Step = { kind: "doctor" } | { kind: "time"; partner: NearbyPartner } | { kind: "sent"; partner: NearbyPartner; id: string };

/**
 * The patient's booking flow on the new API: a short nearest-first list of doctors, each with its next free time, then
 * one screen with the time chips, the consent card and "Send request". With a free time preselected the happy path is
 * pick a doctor, tick to agree, send (three taps after the Book button).
 * No paid ranking, no "Featured", no ratings. Location is asked only when it is not already known; a city can be chosen
 * instead, and no typing is needed.
 */
export function BookFlow({ caseId: caseIdProp, runId: runIdProp, rescheduleId }: { caseId?: string; runId?: string; rescheduleId?: string }) {
  const lang = useUiLang();
  const [fallbackCase] = useState(() => (typeof window === "undefined" || caseIdProp ? {} : readLastCase()));
  const caseId = caseIdProp ?? fallbackCase.caseId;
  const runId = runIdProp ?? fallbackCase.runId;
  const [step, setStep] = useState<Step>({ kind: "doctor" });
  const headingRef = useRef<HTMLHeadingElement>(null);
  useEffect(() => headingRef.current?.focus(), [step.kind]);

  if (rescheduleId) return <RescheduleFlow bookingId={rescheduleId} />;
  return (
    <div className="space-y-4" data-testid="book-flow">
      {step.kind === "doctor" && <DoctorStep lang={lang} headingRef={headingRef} onPick={(partner) => setStep({ kind: "time", partner })} />}
      {step.kind === "time" && (
        <TimeStep
          lang={lang}
          partner={step.partner}
          caseId={caseId}
          runId={runId}
          headingRef={headingRef}
          onBack={() => setStep({ kind: "doctor" })}
          onSent={(id) => {
            saveLastCase(caseId, runId);
            setStep({ kind: "sent", partner: step.partner, id });
          }}
        />
      )}
      {step.kind === "sent" && <SentStep lang={lang} partner={step.partner} id={step.id} headingRef={headingRef} />}
    </div>
  );
}

// ── step 1: doctors ──────────────────────────────────────────────────────────────────────────
function DoctorStep({ lang, headingRef, onPick }: { lang: ReturnType<typeof useUiLang>; headingRef: React.RefObject<HTMLHeadingElement | null>; onPick: (p: NearbyPartner) => void }) {
  const [loc, setLoc] = useState<Loc | null>(null);
  const [asking, setAsking] = useState(false);
  const [denied, setDenied] = useState(false);
  const [ready, setReady] = useState(false);

  // Where to look: a city the person chose earlier, else a location the browser already allowed (no prompt), else ask.
  useEffect(() => {
    let cancelled = false;
    const done = () => !cancelled && setReady(true);
    const city = (() => {
      try {
        return CITIES.find((c) => c.id === window.localStorage.getItem(CITY_KEY));
      } catch {
        return undefined;
      }
    })();
    if (city) {
      setLoc({ lat: city.lat, lng: city.lng, kind: "city", cityId: city.id });
      done();
      return () => void (cancelled = true);
    }
    const perms = typeof navigator !== "undefined" ? navigator.permissions : undefined;
    if (!perms || !navigator.geolocation) {
      done();
      return () => void (cancelled = true);
    }
    perms
      .query({ name: "geolocation" as PermissionName })
      .then((s) => {
        if (s.state === "granted") locate(true);
        else if (s.state === "denied") setDenied(true);
      })
      .catch(() => undefined)
      .finally(done);
    return () => void (cancelled = true);
  }, []);

  function locate(silent = false) {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setDenied(true);
      return;
    }
    if (!silent) setAsking(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setAsking(false);
        setLoc({ lat: pos.coords.latitude, lng: pos.coords.longitude, kind: "gps" });
      },
      () => {
        setAsking(false);
        setDenied(true);
      },
      { timeout: 8000 },
    );
  }

  const chooseCity = (id: string) => {
    const c = CITIES.find((x) => x.id === id);
    if (!c) return;
    try {
      window.localStorage.setItem(CITY_KEY, id);
    } catch {
      /* a convenience only */
    }
    setLoc({ lat: c.lat, lng: c.lng, kind: "city", cityId: id });
  };

  const header = (
    <header className="space-y-1">
      <h2 ref={headingRef} tabIndex={-1} className="font-heading text-2xl text-ink outline-none">{tvp("book.title", {}, lang)}</h2>
      <p className="text-muted-foreground">{tvp(loc ? "book.intro" : "book.locate.body", {}, lang)}</p>
    </header>
  );

  if (!ready) return <>{header}<LoadingState label={tvp("book.loading", {}, lang)} rows={3} /></>;

  if (!loc) {
    return (
      <>
        {header}
        <div className="surface space-y-4 p-5" data-testid="location-card">
          {denied && <p className="text-sm text-muted-foreground" role="status">{tvp("book.locate.denied", {}, lang)}</p>}
          {!denied && (
            <Button size="lg" className="h-12 w-full" disabled={asking} onClick={() => locate()} data-testid="use-location">
              <MapPin aria-hidden className="size-5" /> {tvp("book.locate.allow", {}, lang)}
            </Button>
          )}
          <CityChips lang={lang} onPick={chooseCity} />
        </div>
      </>
    );
  }

  return (
    <>
      {header}
      <DoctorList lang={lang} loc={loc} onPick={onPick} onChangeCity={() => setLoc(null)} />
    </>
  );
}

function CityChips({ lang, onPick }: { lang: ReturnType<typeof useUiLang>; onPick: (id: string) => void }) {
  return (
    <div className="space-y-2">
      <p className="text-sm font-medium" id="city-label">{tvp("book.locate.orCity", {}, lang)}</p>
      <div role="group" aria-labelledby="city-label" className="flex flex-wrap gap-2">
        {CITIES.map((c) => (
          <button
            key={c.id}
            type="button"
            onClick={() => onPick(c.id)}
            className="inline-flex min-h-11 items-center rounded-full border bg-card px-4 text-base hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring"
            data-testid="city-chip"
          >
            {lang === "hi" ? c.hi : c.en}
          </button>
        ))}
      </div>
    </div>
  );
}

function DoctorList({ lang, loc, onPick, onChangeCity }: { lang: ReturnType<typeof useUiLang>; loc: Loc; onPick: (p: NearbyPartner) => void; onChangeCity: () => void }) {
  const key = `visit-nearby:${loc.lat.toFixed(3)}:${loc.lng.toFixed(3)}`;
  const near = useQuery(key, () => api.getNearbyPartners(loc.lat, loc.lng));
  // Distance only: no paid ranking, whatever order the server sent. A lab has no doctor to book.
  const candidates = useMemo(
    () => [...(near.data ?? [])].filter((p) => p.kind !== "lab").sort((a, b) => a.distanceKm - b.distanceKm).slice(0, PROBE),
    [near.data],
  );
  const [probes, setProbes] = useState<Record<string, Probe>>({});
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    let cancelled = false;
    for (const p of candidates) {
      void visitApi
        .getSlots(p.code, 7)
        .then((s) => !cancelled && setProbes((m) => ({ ...m, [p.code]: s.length ? s : "none" })))
        .catch((e) => {
          if (cancelled) return;
          if (e instanceof ApiError && e.status === 404) setUnavailable(true);
          setProbes((m) => ({ ...m, [p.code]: "none" }));
        });
    }
    return () => {
      cancelled = true;
    };
  }, [candidates]);

  if (near.status === "loading" && !near.data) return <LoadingState label={tvp("book.loading", {}, lang)} rows={3} />;
  if (near.status === "error") return <ErrorState body={tvp("book.error", {}, lang)} onRetry={near.reload} />;

  const rows = candidates.filter((p) => probes[p.code] !== "none").slice(0, SHOW);
  const allProbed = candidates.every((p) => probes[p.code] !== undefined);

  return (
    <div className="space-y-3">
      {unavailable && <p className="text-sm text-muted-foreground" role="status">{tvp("book.unavailable", {}, lang)}</p>}
      {allProbed && rows.length === 0 && !unavailable && <EmptyState icon={MapPin} title={tvp("book.none", {}, lang)} />}
      <ul className="space-y-2" data-testid="doctor-list">
        {rows.map((p) => {
          const slots = probes[p.code];
          const first = Array.isArray(slots) ? slots[0] : undefined;
          const next = first ? tvp("book.nextFree", { when: whenLabel(first.start, lang) }, lang) : tvp("book.checking", {}, lang);
          const km = p.distanceKm < 10 ? Math.round(p.distanceKm * 10) / 10 : Math.round(p.distanceKm);
          return (
            <li key={p.id}>
              <button
                type="button"
                disabled={!first}
                onClick={() => onPick(p)}
                aria-label={`${tvp("book.pickDoctor", { clinic: p.label }, lang)}. ${next}`}
                className="surface flex min-h-16 w-full flex-col items-start gap-0.5 p-4 text-left transition-colors hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-60"
                data-testid="doctor-row"
              >
                <span className="flex w-full items-start justify-between gap-2">
                  <span className="min-w-0 text-lg font-medium text-ink">{p.label}</span>
                  <span className="shrink-0 text-sm text-muted-foreground">{tvp("book.distance", { km }, lang)}</span>
                </span>
                {(p.specialty || p.city) && <span className="text-sm text-muted-foreground">{[p.specialty, p.city].filter(Boolean).join(" · ")}</span>}
                {p.address && <span className="text-sm text-muted-foreground" data-testid="doctor-address">{p.address}</span>}
                <span className="text-base text-primary">{next}</span>
              </button>
            </li>
          );
        })}
      </ul>
      <button type="button" onClick={onChangeCity} className="inline-flex min-h-11 items-center text-base font-medium text-primary underline underline-offset-4" data-testid="change-city">
        {tvp("book.changeCity", {}, lang)}
      </button>
    </div>
  );
}

// ── step 2: time, consent, send ──────────────────────────────────────────────────────────────
function TimeStep({ lang, partner, caseId, runId, headingRef, onBack, onSent }: { lang: ReturnType<typeof useUiLang>; partner: NearbyPartner; caseId?: string; runId?: string; headingRef: React.RefObject<HTMLHeadingElement | null>; onBack: () => void; onSent: (id: string) => void }) {
  const slots = useQuery(`visit-slots:${partner.code}`, () => visitApi.getSlots(partner.code, 14));
  const [picked, setPicked] = useState<string | null>(null);
  const list = slots.data ?? [];
  // The clinic's next free slot is preselected, so "Send request" is one tap away once the consent tick is given.
  const slot = picked && list.some((s) => s.start === picked) ? picked : (list[0]?.start ?? null);

  const people = usePeople();
  const cases = useCases();
  const whoList = useMemo(() => (people.data?.people ?? []).map(toWho).sort((a, b) => Number(b.isSelf) - Number(a.isSelf)), [people.data]);
  const casePerson = cases.data?.find((c) => c.id === caseId)?.personId;
  const [whoId, setWhoId] = useState<string | null>(null);
  const who: Who | undefined = whoList.find((w) => w.id === whoId) ?? whoList.find((w) => w.id === casePerson) ?? whoList.find((w) => w.isSelf) ?? whoList[0];

  const caseGiven = !!caseId && !!runId;
  const briefAllowed = caseGiven && !!who && (casePerson ? who.id === casePerson : who.isSelf);
  const briefQ = useQuery(`visit-brief:${caseId ?? ""}`, () => visitApi.getDoctorBrief(caseId!), { enabled: caseGiven });
  const brief: BriefState = !briefAllowed ? { status: "none" } : briefQ.status === "loading" && !briefQ.data ? { status: "loading" } : briefQ.data ? { status: "ready", brief: briefQ.data } : { status: "none" };
  const [briefOn, setBriefOn] = useState(true);
  const [days, setDays] = useState(DEFAULT_DAYS);
  const [phoneOn, setPhoneOn] = useState(false);
  const [agree, setAgree] = useState(false);
  const [state, setState] = useState<"idle" | "sending" | "taken" | "error" | "pending" | "many" | "already" | "version" | "unavailable">("idle");

  const detailsOk = !!who && who.age !== null && who.sex !== null;
  const canSend = !!slot && !!who && detailsOk && agree && state !== "sending";

  const send = async () => {
    if (!slot || !who || who.age === null || who.sex === null) return;
    const shareBrief = briefOn && brief.status === "ready" && caseGiven;
    setState("sending");
    try {
      const id = await visitApi.createBooking({
        code: partner.code,
        slotStart: slot,
        consentVersion: VISIT_CONSENT_VERSION,
        share: { brief: shareBrief, contact: false, days },
        patient: { name: who.name, age: who.age, sex: who.sex, bookedFor: who.isSelf ? "self" : "someone_else" },
        ...(shareBrief ? { caseId, runId } : {}),
      });
      onSent(id);
    } catch (e) {
      const r = reasonOf(e);
      if (r === "slot_unavailable") {
        setPicked(null);
        slots.reload();
        setState("taken");
      } else if (r === "too_many_pending") setState("pending");
      else if (r === "too_many_requests") setState("many");
      else if (r === "already_requested_here") setState("already");
      else if (r === "consent_version_outdated") setState("version");
      else if (e instanceof ApiError && e.status === 404) setState("unavailable");
      else setState("error");
    }
  };

  const msg: Record<string, string> = {
    taken: "send.err.taken",
    error: "send.err.generic",
    pending: "send.err.pending",
    many: "send.err.many",
    already: "send.err.already",
    version: "send.err.version",
    unavailable: "book.unavailable",
  };

  return (
    <div className="space-y-4" data-testid="time-step">
      <button type="button" onClick={onBack} className="inline-flex min-h-11 items-center gap-1 text-base font-medium text-primary" data-testid="back-to-doctors">
        <ChevronLeft aria-hidden className="size-5" /> {tvp("book.back", {}, lang)}
      </button>
      <header className="space-y-1">
        <h2 ref={headingRef} tabIndex={-1} className="font-heading text-2xl text-ink outline-none">{partner.label}</h2>
        <p className="text-muted-foreground">{[partner.specialty, partner.city].filter(Boolean).join(" · ")}</p>
        {partner.address && <p className="text-sm text-muted-foreground">{partner.address}</p>}
      </header>

      {slots.status === "loading" && !slots.data ? (
        <LoadingState label={tvp("common.loading", {}, lang)} rows={2} />
      ) : (
        <section className="space-y-2" aria-label={tvp("slot.title", {}, lang)}>
          <h3 className="text-lg font-medium text-ink">{tvp("slot.title", {}, lang)}</h3>
          <SlotPicker slots={list} value={slot} onChange={(s) => { setPicked(s); if (state === "taken") setState("idle"); }} lang={lang} />
        </section>
      )}

      {who && (
        <ConsentCard
          lang={lang}
          clinic={partner.label}
          people={whoList}
          who={who}
          onWho={setWhoId}
          brief={brief}
          briefOn={briefOn}
          onBriefOn={setBriefOn}
          days={days}
          onDays={setDays}
          phoneOn={phoneOn}
          onPhoneOn={setPhoneOn}
          agree={agree}
          onAgree={setAgree}
        />
      )}

      {state in msg && (
        <p role="alert" className="text-base text-destructive" data-testid="send-error">
          {tvp(msg[state], {}, lang)}
          {state === "already" && <> <Link href="/appointments/" className="font-medium underline">{tvp("send.mine", {}, lang)}</Link></>}
        </p>
      )}

      <Button size="lg" className="h-14 w-full rounded-2xl text-base" disabled={!canSend} onClick={() => void send()} data-testid="send-request">
        {state === "sending" ? tvp("send.sending", {}, lang) : tvp("send.button", {}, lang)}
      </Button>
      <p className="text-center text-sm text-muted-foreground">{tvp("consent.notDoctor", {}, lang)}</p>
    </div>
  );
}

// ── step 3: sent ─────────────────────────────────────────────────────────────────────────────
function SentStep({ lang, partner, id, headingRef }: { lang: ReturnType<typeof useUiLang>; partner: NearbyPartner; id: string; headingRef: React.RefObject<HTMLHeadingElement | null> }) {
  const mine = useMyBookings();
  const booking = mine.data?.find((b) => b.id === id);
  return (
    <div className="space-y-4" data-testid="sent-step">
      <div className="surface space-y-1 border-l-[3px] border-l-ok p-5" role="status">
        <h2 ref={headingRef} tabIndex={-1} className="font-heading text-2xl text-ink outline-none" data-testid="request-sent">{tvp("send.sentTitle", {}, lang)}</h2>
        <p>{tvp("send.sentBody", { clinic: partner.label }, lang)}</p>
      </div>
      {booking ? (
        <ul><BookingCard booking={booking} lang={lang} /></ul>
      ) : (
        mine.status === "loading" && <LoadingState rows={1} />
      )}
      <Link href="/appointments/" className="inline-flex min-h-12 items-center text-base font-medium text-primary underline underline-offset-4" data-testid="my-bookings-link">
        {tvp("send.mine", {}, lang)}
      </Link>
    </div>
  );
}
