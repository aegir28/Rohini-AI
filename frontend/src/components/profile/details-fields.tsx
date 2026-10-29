"use client";

import { useId } from "react";
import type { Lang } from "@/domain/case-report";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { needsMonths, needsPregnancy, type Details, type Pregnancy, type SexChoice } from "@/lib/profile/details";
import { tp } from "@/i18n/profile-text";
import { cn } from "@/lib/utils";

const SEXES: SexChoice[] = ["F", "M", "other", "none"];
const PREGNANCY: Pregnancy[] = ["pregnant", "not_pregnant", "unknown"];

const chip = (on: boolean) =>
  cn(
    "min-h-12 rounded-full border px-4 py-2 text-base transition-colors focus-visible:outline-2 focus-visible:outline-ring",
    on ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-secondary",
  );

/** Age (months only under 2), sex, and pregnancy only when it applies. The same fields everywhere they are asked. */
export function DetailsFields({
  value,
  onChange,
  lang,
  errorId,
}: {
  value: Details;
  onChange: (next: Details) => void;
  lang: Lang;
  errorId?: string;
}) {
  const ids = { age: useId(), months: useId() };
  const set = (patch: Partial<Details>) => onChange({ ...value, ...patch });
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap gap-3">
        <div className="space-y-1.5">
          <Label htmlFor={ids.age}>{tp("profile.age", {}, lang)}</Label>
          <Input
            id={ids.age}
            type="number"
            inputMode="numeric"
            min={0}
            max={120}
            value={value.years}
            onChange={(e) => set({ years: e.target.value })}
            aria-describedby={errorId}
            className="h-12 w-28"
          />
        </div>
        {needsMonths(value) && (
          <div className="space-y-1.5">
            <Label htmlFor={ids.months}>{tp("profile.months", {}, lang)}</Label>
            <Input
              id={ids.months}
              type="number"
              inputMode="numeric"
              min={0}
              max={11}
              value={value.months}
              onChange={(e) => set({ months: e.target.value })}
              aria-describedby={errorId}
              className="h-12 w-24"
            />
          </div>
        )}
      </div>
      <fieldset className="space-y-2">
        <legend className="text-base font-medium">{tp("profile.sex", {}, lang)}</legend>
        <div role="radiogroup" aria-label={tp("profile.sex", {}, lang)} className="flex flex-wrap gap-2">
          {SEXES.map((s) => (
            <button key={s} type="button" role="radio" aria-checked={value.sex === s} onClick={() => set({ sex: s })} className={chip(value.sex === s)}>
              {tp(`profile.sex.${s}`, {}, lang)}
            </button>
          ))}
        </div>
      </fieldset>
      {needsPregnancy(value) && (
        <fieldset className="space-y-2">
          <legend className="text-base font-medium">{tp("profile.pregnancy", {}, lang)}</legend>
          <div role="radiogroup" aria-label={tp("profile.pregnancy", {}, lang)} className="flex flex-wrap gap-2">
            {PREGNANCY.map((p) => (
              <button key={p} type="button" role="radio" aria-checked={value.pregnancy === p} onClick={() => set({ pregnancy: value.pregnancy === p ? null : p })} className={chip(value.pregnancy === p)}>
                {tp(`profile.pregnancy.${p}`, {}, lang)}
              </button>
            ))}
          </div>
        </fieldset>
      )}
    </div>
  );
}
