"use client";

import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import type { ReportLanguage } from "@/domain/types";
import { LANGUAGE_QUESTION, REPORT_LANGUAGES } from "@/features/settings/report-language";

/** The one question about language, asked when a case starts. */
export function LanguagePicker({ value, onChange, legend = LANGUAGE_QUESTION }: { value: ReportLanguage; onChange: (v: ReportLanguage) => void; legend?: string }) {
  return (
    <fieldset className="space-y-2">
      <legend className="text-sm font-medium">{legend}</legend>
      <RadioGroup value={value} onValueChange={(v) => onChange(v as ReportLanguage)} className="flex flex-wrap gap-2" aria-label={legend}>
        {REPORT_LANGUAGES.map((l) => (
          <label key={l.value} className="flex min-h-11 cursor-pointer items-center gap-2 rounded-full border px-4 py-2 has-data-checked:border-primary has-data-checked:bg-accent/50">
            <RadioGroupItem value={l.value} /> <span>{l.label}</span>
          </label>
        ))}
      </RadioGroup>
    </fieldset>
  );
}
