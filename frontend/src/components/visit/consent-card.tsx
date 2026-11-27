"use client";

import { useState } from "react";
import type { Lang } from "@/domain/case-report";
import type { DoctorBrief } from "@/domain/doctor-brief";
import { tvp } from "@/i18n/visit-patient-text";
import { cn } from "@/lib/utils";
import { DoctorBriefPreview, type DetailField, type DetailTicks } from "./doctor-brief-preview";

/** Who the booking is for, with what the clinic needs to know. Age and sex may be missing for an old family entry. */
export type Who = { id: string; name: string; age: number | null; sex: "female" | "male" | "other" | null; isSelf: boolean };

export type BriefState = { status: "none" } | { status: "loading" } | { status: "ready"; brief: DoctorBrief };

export const DAY_CHOICES = [7, 14, 30, 60] as const;
export const DEFAULT_DAYS = 30;

export type ConsentCardProps = {
  lang: Lang;
  clinic: string;
  people: Who[];
  who: Who;
  onWho: (id: string) => void;
  brief: BriefState;
  briefOn: boolean;
  onBriefOn: (on: boolean) => void;
  days: number;
  onDays: (n: number) => void;
  /** The phone the clinic may see once the booking is confirmed. Absent when the account has none: no extra form field. */
  phone?: string;
  phoneOn: boolean;
  onPhoneOn: (on: boolean) => void;
  agree: boolean;
  onAgree: (on: boolean) => void;
};

const chip = "inline-flex min-h-11 items-center justify-center rounded-full border px-4 text-base transition-colors focus-visible:outline-2 focus-visible:outline-ring";
const row = "flex min-h-12 cursor-pointer items-center gap-3 py-1 text-base";
const box = "size-6 shrink-0 accent-[var(--primary)]";

/**
 * The consent v2 card, in the LAST step, above the Send button. It states what is sent, to whom, for how long, and that
 * the patient can stop at any time. Wording is a DRAFT FOR COUNSEL (src/i18n/visit-patient-text.ts, keys "consent.").
 * It asks for exactly one explicit tick to send; the one-page brief is a separate tick; a phone is a separate tick and is
 * offered only if the account has one. Name, age and sex are what the clinic needs to book, so they are shown as sent
 * with every request (the API requires them).
 */
export function ConsentCard(p: ConsentCardProps) {
  const { lang, who } = p;
  const [ticks, setTicks] = useState<DetailTicks>({ name: true, age: true, sex: true, phone: false });
  const sexLabel = who.sex ? tvp(`consent.sex.${who.sex}`, {}, lang) : "";
  const ageLabel = who.age === null ? "" : tvp("consent.age", { age: who.age }, lang);
  const child = who.age !== null && who.age < 18;
  const required: DetailField[] = ["name", "age", "sex"];
  const briefReady = p.brief.status === "ready";

  return (
    <section aria-label={tvp("consent.for", {}, lang)} className="surface space-y-3 p-4" data-testid="consent-card">
      <div className="space-y-2">
        <p className="text-sm font-medium" id="consent-for">{tvp("consent.for", {}, lang)}</p>
        {p.people.length > 1 ? (
          <div role="group" aria-labelledby="consent-for" className="flex flex-wrap gap-2">
            {p.people.map((o) => (
              <button
                key={o.id}
                type="button"
                aria-pressed={o.id === who.id}
                onClick={() => p.onWho(o.id)}
                className={cn(chip, o.id === who.id ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-secondary")}
                data-testid="who-chip"
              >
                {o.isSelf ? tvp("consent.me", {}, lang) : o.name}
                {o.age !== null && ` · ${tvp("consent.age", { age: o.age }, lang)}`}
              </button>
            ))}
          </div>
        ) : (
          <p className="text-base">{tvp("consent.me", {}, lang)}{ageLabel && ` · ${ageLabel}`}</p>
        )}
        {child && <p className="text-sm font-medium text-ink" data-testid="child-note">{tvp("consent.child", {}, lang)}</p>}
        {(who.age === null || who.sex === null) && (
          <p className="text-sm text-destructive" role="alert" data-testid="need-details">{tvp("consent.needDetails", { name: who.name }, lang)}</p>
        )}
      </div>

      {who.age !== null && who.sex !== null && (
        <p className="text-sm text-muted-foreground">{tvp("consent.always", { name: who.name, age: ageLabel, sex: sexLabel }, lang)}</p>
      )}

      {(p.brief.status !== "none") && (
        <div className="space-y-2 border-t pt-3">
          <label className={row}>
            <input type="checkbox" className={box} checked={p.briefOn && briefReady} disabled={!briefReady} onChange={(e) => p.onBriefOn(e.target.checked)} data-testid="brief-tick" />
            <span>{tvp("consent.brief", {}, lang)}</span>
          </label>
          {p.brief.status === "loading" && <p className="text-sm text-muted-foreground" role="status">{tvp("consent.briefLoading", {}, lang)}</p>}
          {p.brief.status === "ready" && (
            <details className="rounded-xl border bg-background" data-testid="brief-details-toggle">
              <summary className="flex min-h-11 cursor-pointer items-center px-3 text-base font-medium text-primary">{tvp("consent.seeBrief", {}, lang)}</summary>
              <div className="p-2">
                <DoctorBriefPreview
                  brief={p.brief.brief}
                  lang={lang}
                  details={{ name: who.name, age: who.age === null ? "" : String(who.age), sex: sexLabel, ...(p.phone ? { phone: p.phone } : {}) }}
                  ticks={{ ...ticks, phone: p.phoneOn }}
                  onTick={(f, c) => {
                    if (f === "phone") p.onPhoneOn(c);
                    else setTicks((t) => ({ ...t, [f]: c }));
                  }}
                  required={required}
                  requiredLabel={tvp("consent.required", {}, lang)}
                />
              </div>
            </details>
          )}
          {p.briefOn && briefReady && (
            <div role="group" aria-label={tvp("consent.days", {}, lang)} className="space-y-1">
              <p className="text-sm text-muted-foreground">{tvp("consent.days", {}, lang)}</p>
              <div className="flex flex-wrap gap-2">
                {DAY_CHOICES.map((n) => (
                  <button
                    key={n}
                    type="button"
                    aria-pressed={p.days === n}
                    onClick={() => p.onDays(n)}
                    className={cn(chip, p.days === n ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-secondary")}
                    data-testid="days-chip"
                  >
                    {tvp("consent.daysN", { n }, lang)}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      <p className="text-sm text-muted-foreground">{tvp("consent.stop", {}, lang)}</p>
      <p className="text-sm text-muted-foreground">{tvp("consent.note", {}, lang)}</p>

      <label className={cn(row, "items-start rounded-xl border p-3")}>
        <input type="checkbox" className={cn(box, "mt-0.5")} checked={p.agree} onChange={(e) => p.onAgree(e.target.checked)} data-testid="agree-tick" />
        <span className="font-medium">{tvp("consent.agree", { clinic: p.clinic }, lang)}</span>
      </label>
    </section>
  );
}
