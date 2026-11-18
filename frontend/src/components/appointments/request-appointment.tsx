"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { CalendarCheck, Check, Phone } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState, LoadingState } from "@/components/medical/states";
import { caseTitle } from "@/components/case/case-row";
import type { OpenDay, Slot } from "@/domain/appointments";
import type { CaseSummary } from "@/domain/types";
import { useCases } from "@/features/case/hooks";
import { useUiLang } from "@/features/family/language";
import { tap } from "@/i18n/appointments-text";
import { ApiError, api } from "@/lib/api";
import { dayLabel } from "./appointment-parts";
import { useQuery } from "@/lib/use-query";
import { cn } from "@/lib/utils";

const SLOTS: Slot[] = ["morning", "afternoon", "evening"];
const DAYS = 14;
const LOCALES = { en: "en-IN", hi: "hi-IN", hinglish: "en-IN" } as const;

const sendable = (c: CaseSummary) => (c.status === "complete" || c.status === "partial") && !!c.runId;

/** The next two weeks as local dates (the clinic's own day), each with a short label. */
export function nextDays(now: Date, lang: keyof typeof LOCALES): { value: string; label: string }[] {
  const fmt = new Intl.DateTimeFormat(LOCALES[lang], { weekday: "short", day: "numeric", month: "short" });
  return Array.from({ length: DAYS }, (_, i) => {
    const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() + i);
    const value = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    const label = i === 0 ? tap("appt.today", {}, lang) : i === 1 ? tap("appt.tomorrow", {}, lang) : fmt.format(d);
    return { value, label };
  });
}

/** The server's plain refusal when a part of the day is closed or filled up since the list was loaded. */
const isTaken = (e: unknown) => e instanceof ApiError && e.status === 409 && /just taken/i.test(e.message);

/**
 * Ask a clinic for a day and a part of the day. It is a request, not a booking: the clinic answers inside the app.
 * Nothing is sent until the patient ticks consent; an attached case and the typed label are the only things the clinic
 * ever sees, and a clinic that is not taking patients reads the same as a code that never existed.
 */
export function RequestAppointment({ code, phone, initialCaseId }: { code: string; phone?: string; initialCaseId?: string }) {
  const lang = useUiLang();
  const clinic = useQuery(`clinic-lookup:${code}`, () => api.lookupClinic(code).catch(() => null));
  // Which parts of the next 14 days are open. When this cannot be loaded the form falls back to every day and the
  // server still refuses a closed part (409), so nothing can be booked into a closed time.
  const open = useQuery<OpenDay[] | null>(`clinic-slots:${code}`, async () => {
    try {
      return await api.getClinicOpenSlots(code);
    } catch {
      return null;
    }
  });
  const cases = useCases();
  const all = useMemo(() => nextDays(new Date(), lang), [lang]);
  const [day, setDay] = useState<string | null>(null);
  const [slot, setSlot] = useState<Slot | null>(null);
  const [label, setLabel] = useState("");
  const [caseId, setCaseId] = useState<string>(initialCaseId ?? "");
  const [consent, setConsent] = useState(false);
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error" | "tooMany" | "taken">("idle");

  if (clinic.status === "loading" && clinic.data === undefined) return <LoadingState rows={2} />;
  if (!clinic.data) return <EmptyState icon={CalendarCheck} title={tap("appt.closed", {}, lang)} />;
  if (open.status === "loading" && open.data === undefined) return <LoadingState rows={2} />;
  const openDays = open.data ?? null;
  const labels = new Map(all.map((d) => [d.value, d.label]));
  // Only days with at least one open part; without a list, every day.
  const days = openDays
    ? openDays.filter((d) => d.morning || d.afternoon || d.evening).map((d) => ({ value: d.date, label: labels.get(d.date) ?? dayLabel(d.date, lang) }))
    : all;
  const partOpen = (s: Slot) => {
    if (!day || !openDays) return true;
    const d = openDays.find((x) => x.date === day);
    return !!d && d[s];
  };
  const name = clinic.data.label;
  const ready = (cases.data ?? []).filter(sendable);

  const send = async () => {
    if (!day || !slot) return;
    const picked = ready.find((c) => c.id === caseId);
    setState("sending");
    try {
      await api.requestAppointment({
        code,
        date: day,
        slot,
        label: label.trim() || undefined,
        caseId: picked?.id,
        runId: picked?.runId,
      });
      setState("sent");
    } catch (e) {
      if (isTaken(e)) {
        setSlot(null);
        open.reload();
        setState("taken");
      } else setState(e instanceof ApiError && e.status === 409 ? "tooMany" : "error");
    }
  };

  if (state === "sent") {
    return (
      <div className="space-y-4">
        <div className="surface flex items-center gap-3 border-l-[3px] border-l-ok p-5" role="status" data-testid="appt-sent">
          <Check aria-hidden className="size-6 shrink-0 text-ok" />
          <p>{tap("appt.sent", { clinic: name }, lang)}</p>
        </div>
        <Link href="/appointments" className="inline-flex min-h-12 items-center font-medium text-primary underline underline-offset-4">
          {tap("appt.mineTitle", {}, lang)}
        </Link>
      </div>
    );
  }

  if (openDays && days.length === 0) {
    return (
      <div className="space-y-4" data-testid="appt-none-open">
        <EmptyState icon={CalendarCheck} title={tap("appt.noneOpen", {}, lang)} />
        {phone && (
          <a
            href={`tel:${phone}`}
            className="inline-flex min-h-12 items-center gap-2 rounded-full border px-5 text-base font-medium transition-colors hover:bg-foreground/5"
          >
            <Phone aria-hidden className="size-4" /> {tap("appt.call", {}, lang)}
          </a>
        )}
      </div>
    );
  }

  const choice = "surface flex min-h-12 cursor-pointer items-center justify-center rounded-xl border px-3 py-2 text-center text-base";
  const off = "cursor-not-allowed opacity-50";
  const on = "border-primary ring-2 ring-primary/30";

  return (
    <div className="space-y-5" data-testid="request-appointment">
      <p className="text-muted-foreground">{tap("appt.intro", { clinic: name }, lang)}</p>

      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">{tap("appt.day", {}, lang)}</legend>
        <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
          {days.map((d) => (
            <label key={d.value} className={cn(choice, day === d.value && on)}>
              <input
                type="radio"
                name="day"
                value={d.value}
                checked={day === d.value}
                onChange={() => {
                  setDay(d.value);
                  setState("idle");
                  const parts = openDays?.find((x) => x.date === d.value);
                  if (parts && slot && !parts[slot]) setSlot(null);
                }}
                className="sr-only"
              />
              {d.label}
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">{tap("appt.slot", {}, lang)}</legend>
        <div className="grid gap-2 sm:grid-cols-3">
          {SLOTS.map((s) => {
            const available = partOpen(s);
            return (
              <label key={s} className={cn(choice, slot === s && on, !available && off)}>
                <input type="radio" name="slot" value={s} checked={slot === s} disabled={!available} onChange={() => setSlot(s)} className="sr-only" />
                {tap(`appt.slot.${s}`, {}, lang)}
                {!available && ` · ${tap("appt.closedTag", {}, lang)}`}
              </label>
            );
          })}
        </div>
      </fieldset>

      <div className="space-y-1">
        <label htmlFor="appt-label" className="text-sm font-medium">{tap("appt.label", {}, lang)}</label>
        <input
          id="appt-label"
          value={label}
          maxLength={80}
          onChange={(e) => setLabel(e.target.value)}
          className="block h-11 w-full rounded-xl border bg-card px-3 text-base"
        />
        <p className="text-sm text-muted-foreground">{tap("appt.labelHint", {}, lang)}</p>
      </div>

      {ready.length > 0 && (
        <div className="space-y-1">
          <label htmlFor="appt-case" className="text-sm font-medium">{tap("appt.attach", {}, lang)}</label>
          <select
            id="appt-case"
            value={caseId}
            onChange={(e) => setCaseId(e.target.value)}
            className="block h-11 w-full rounded-xl border bg-card px-3 text-base"
          >
            <option value="">{tap("appt.noCase", {}, lang)}</option>
            {ready.map((c) => <option key={c.id} value={c.id}>{caseTitle(c)}</option>)}
          </select>
        </div>
      )}

      <label className="flex cursor-pointer items-start gap-3 text-sm">
        <input
          type="checkbox"
          checked={consent}
          onChange={(e) => setConsent(e.target.checked)}
          className="mt-0.5 size-4 shrink-0 accent-[var(--accent-brand)]"
          data-testid="appt-consent"
        />
        <span>{tap("appt.consent", { clinic: name }, lang)}</span>
      </label>

      <Button size="lg" className="h-12 rounded-2xl" disabled={!day || !slot || !consent || state === "sending"} onClick={() => void send()}>
        {state === "sending" ? tap("appt.sending", {}, lang) : tap("appt.send", {}, lang)}
      </Button>
      {(state === "error" || state === "tooMany" || state === "taken") && (
        <p role="alert" className="text-sm text-destructive">
          {state === "taken" ? tap("appt.taken", {}, lang) : state === "tooMany" ? tap("appt.tooMany", {}, lang) : tap("appt.error", {}, lang)}
        </p>
      )}
    </div>
  );
}
