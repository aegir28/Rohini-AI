"use client";

import { useMemo } from "react";
import type { Lang } from "@/domain/case-report";
import type { VisitSlot } from "@/domain/visit-patient";
import { dayLabel, groupByDay, istDay, istTime } from "@/features/visit/time";
import { tvp } from "@/i18n/visit-patient-text";
import { cn } from "@/lib/utils";

const chip = "inline-flex min-h-11 min-w-11 items-center justify-center rounded-full border px-4 text-base transition-colors focus-visible:outline-2 focus-visible:outline-ring";
const on = "border-primary bg-primary text-primary-foreground";
const off = "bg-card hover:bg-secondary";

/**
 * Day chips, then clock-time chips for the chosen day. One tap picks a time; nothing is typed. The parent preselects the
 * clinic's next free slot, so the picker usually needs no tap at all. Chips are at least 44 px high.
 */
export function SlotPicker({ slots, value, onChange, lang }: { slots: VisitSlot[]; value: string | null; onChange: (start: string) => void; lang: Lang }) {
  const days = useMemo(() => groupByDay(slots), [slots]);
  const chosenDay = value ? istDay(value) : days[0]?.day;
  const times = days.find((d) => d.day === chosenDay)?.slots ?? [];

  if (days.length === 0) return <p className="text-muted-foreground" data-testid="slot-none">{tvp("slot.none", {}, lang)}</p>;

  return (
    <div className="space-y-4" data-testid="slot-picker">
      <div role="group" aria-label={tvp("slot.day", {}, lang)} className="flex flex-wrap gap-2">
        {days.map((d) => (
          <button
            key={d.day}
            type="button"
            aria-pressed={d.day === chosenDay}
            onClick={() => d.day !== chosenDay && onChange(d.slots[0].start)}
            className={cn(chip, d.day === chosenDay ? on : off)}
            data-testid="day-chip"
          >
            {dayLabel(d.day, lang)}
          </button>
        ))}
      </div>
      <div role="group" aria-label={tvp("slot.time", {}, lang)} className="flex flex-wrap gap-2">
        {times.map((s) => (
          <button
            key={s.start}
            type="button"
            aria-pressed={s.start === value}
            onClick={() => onChange(s.start)}
            className={cn(chip, s.start === value ? on : off)}
            data-testid="time-chip"
          >
            {istTime(s.start)}
          </button>
        ))}
      </div>
    </div>
  );
}
