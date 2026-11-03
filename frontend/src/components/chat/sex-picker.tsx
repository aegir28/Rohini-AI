"use client";

import type { Sex } from "@/domain/types";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

const OPTIONS: readonly (readonly [Sex, string])[] = [["F", "Female"], ["M", "Male"], ["X", "Other"]];

/**
 * Sex is asked, never assumed: nothing is selected until the person chooses, and continuing without a choice is stopped
 * with a plain message (the caller validates; `invalid` only marks the group for assistive technology).
 */
export function SexPicker({ value, onChange, invalid, describedBy }: { value: Sex | null; onChange: (v: Sex) => void; invalid?: boolean; describedBy?: string }) {
  return (
    <fieldset className="min-w-0">
      <legend className="mb-2 text-sm leading-none font-medium">{t("sex.label")}</legend>
      <div role="radiogroup" aria-label={t("sex.label")} aria-required="true" aria-invalid={invalid || undefined} aria-describedby={describedBy} className="flex gap-2">
        {OPTIONS.map(([v, label]) => (
          <button
            key={v}
            type="button"
            role="radio"
            aria-checked={value === v}
            onClick={() => onChange(v)}
            className={cn(
              "rounded-full border px-4 py-2 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-ring",
              value === v ? "border-primary bg-primary text-primary-foreground" : cn("bg-card hover:bg-secondary", invalid && "border-destructive/60"),
            )}
          >
            {label}
          </button>
        ))}
      </div>
    </fieldset>
  );
}

export const SEX_REQUIRED_MESSAGE = "Please choose one for sex. We use it only to understand your reports.";
