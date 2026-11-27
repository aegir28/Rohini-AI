"use client";

import type { Lang } from "@/domain/case-report";
import type { BriefResult, DoctorBrief } from "@/domain/doctor-brief";
import { tv } from "@/i18n/visit-text";

/** The patient's details a clinic may be sent. Strings are shown as given; an empty string means "not added". */
export type PatientDetails = { name: string; age: string; sex: string; phone?: string };
export type DetailField = keyof PatientDetails;
/** One tick per field: true means the patient agrees to share that field. */
export type DetailTicks = Record<DetailField, boolean>;

export type DoctorBriefPreviewProps = {
  /** The brief from GET /cases/{id}/doctor-brief (decode with `decodeDoctorBrief`). */
  brief: DoctorBrief;
  lang: Lang;
  /** The patient's own details. `phone` is optional: pass `undefined` to leave the phone row out. */
  details: PatientDetails;
  /** Which fields are ticked. A field with no value cannot be ticked. */
  ticks: DetailTicks;
  /** Called when the patient ticks or unticks one field. The component keeps no state of its own. */
  onTick: (field: DetailField, checked: boolean) => void;
  /** Fields the booking cannot be made without (name, age, sex): shown ticked and locked, with `requiredLabel` beside them. */
  required?: DetailField[];
  requiredLabel?: string;
};

function resultLine(r: BriefResult, lang: Lang): string {
  const range = r.range ? ` (${tv("brief.range", { range: r.range }, lang)})` : "";
  return `${r.name} ${r.value}${range}${r.date ? ` · ${r.date}` : ""}`;
}

function Block({ title, lines, testId }: { title: string; lines: string[]; testId: string }) {
  return (
    <section aria-label={title} data-testid={testId} className="space-y-1">
      <h3 className="text-base font-medium text-ink">{title}</h3>
      <ul className="space-y-1 text-base">
        {lines.map((l, i) => (
          <li key={i} className="flex gap-2">
            <span aria-hidden className="mt-2.5 size-1.5 shrink-0 rounded-full bg-primary" />
            <span>{l}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

/**
 * "This is what the doctor will see": the brief in short readable blocks, then the patient's details, each with its
 * own tick. Presentational only: it takes the brief and the ticks as props and reports ticks through `onTick`.
 * It is not wired into booking yet. It shows facts as written and never a possible condition, a link or advice.
 */
export function DoctorBriefPreview({ brief, lang, details, ticks, onTick, required = [], requiredLabel }: DoctorBriefPreviewProps) {
  const fields: DetailField[] = details.phone === undefined ? ["name", "age", "sex"] : ["name", "age", "sex", "phone"];
  const blocks: { id: string; title: string; lines: string[] }[] = [
    { id: "reason", title: tv("brief.reason", {}, lang), lines: brief.reason },
    { id: "medicines", title: tv("brief.medicines", {}, lang), lines: brief.medicines },
    { id: "conditions", title: tv("brief.conditions", {}, lang), lines: brief.conditions },
    {
      id: "allergies",
      title: tv("brief.allergies", {}, lang),
      lines: brief.allergiesNoneKnown || brief.allergies.length === 0 ? [tv("brief.noneKnown", {}, lang)] : brief.allergies,
    },
    { id: "results", title: tv("brief.results", {}, lang), lines: brief.results.map((r) => resultLine(r, lang)) },
    { id: "done", title: tv("brief.done", {}, lang), lines: brief.done },
    { id: "pending", title: tv("brief.pending", {}, lang), lines: brief.pending },
    { id: "questions", title: tv("brief.questions", {}, lang), lines: brief.questions },
  ];
  return (
    <section aria-label={tv("brief.title", {}, lang)} data-testid="doctor-brief-preview" className="space-y-5 rounded-2xl border bg-card p-5">
      <header className="space-y-1">
        <h2 className="font-heading text-xl text-ink">{tv("brief.title", {}, lang)}</h2>
        <p className="text-sm text-muted-foreground">{tv("brief.intro", {}, lang)}</p>
      </header>

      {blocks.filter((b) => b.lines.length > 0).map((b) => <Block key={b.id} title={b.title} lines={b.lines} testId={`brief-${b.id}`} />)}

      <section aria-label={tv("brief.details", {}, lang)} data-testid="brief-details" className="space-y-2 border-t pt-4">
        <h3 className="text-base font-medium text-ink">{tv("brief.details", {}, lang)}</h3>
        <p className="text-sm text-muted-foreground">{tv("brief.detailsHint", {}, lang)}</p>
        <ul className="space-y-1">
          {fields.map((f) => {
            const value = (details[f] ?? "").trim();
            const label = tv(`brief.field.${f}`, {}, lang);
            const locked = required.includes(f) && value !== "";
            return (
              <li key={f} className="flex min-h-12 items-center justify-between gap-3" data-testid={`detail-${f}`}>
                <span className="min-w-0">
                  <span className="block text-sm text-muted-foreground">{label}</span>
                  <span className="block truncate text-base">{value || tv("brief.notAdded", {}, lang)}</span>
                  {locked && requiredLabel && <span className="block text-sm text-muted-foreground">{requiredLabel}</span>}
                </span>
                <input
                  type="checkbox"
                  className="size-6 shrink-0 accent-[var(--primary)]"
                  aria-label={tv("brief.share", { field: label }, lang)}
                  checked={(ticks[f] || locked) && value !== ""}
                  disabled={value === "" || locked}
                  onChange={(e) => onTick(f, e.target.checked)}
                />
              </li>
            );
          })}
        </ul>
      </section>
    </section>
  );
}
