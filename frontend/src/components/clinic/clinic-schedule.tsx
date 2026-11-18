"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { LoadingState } from "@/components/medical/states";
import type { ClinicSchedule, ScheduleRow, Slot } from "@/domain/appointments";
import { useClinicSchedule } from "@/features/appointments/hooks";
import { useUiLang } from "@/features/family/language";
import { tap } from "@/i18n/appointments-text";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

const SLOTS: Slot[] = ["morning", "afternoon", "evening"];
const WEEKDAYS = [0, 1, 2, 3, 4, 5, 6] as const;
export const DEFAULT_CAPACITY = 10;
const key = (weekday: number, slot: Slot) => `${weekday}:${slot}`;

/** A clinic that has set nothing is open every day; a saved schedule opens exactly the parts with a capacity above 0. */
export function openState(schedule: ClinicSchedule): { open: Record<string, boolean>; capacity: number } {
  const open: Record<string, boolean> = {};
  let capacity = 0;
  for (const w of WEEKDAYS) {
    for (const s of SLOTS) {
      const row = schedule.rows.find((r) => r.weekday === w && r.slot === s);
      open[key(w, s)] = schedule.custom ? (row?.capacity ?? 0) > 0 : true;
      capacity = Math.max(capacity, row?.capacity ?? 0);
    }
  }
  return { open, capacity: capacity > 0 ? capacity : DEFAULT_CAPACITY };
}

/** All 21 parts of the week, each with the capacity when open and 0 when closed. */
export function scheduleRows(open: Record<string, boolean>, capacity: number): ScheduleRow[] {
  return WEEKDAYS.flatMap((weekday) => SLOTS.map((slot) => ({ weekday, slot, capacity: open[key(weekday, slot)] ? capacity : 0 })));
}

type Status = "idle" | "saving" | "saved" | "reset" | "error";

function Editor({ partnerId, schedule }: { partnerId: string; schedule: ClinicSchedule }) {
  const lang = useUiLang();
  const initial = openState(schedule);
  const [open, setOpen] = useState(initial.open);
  const [capacity, setCapacity] = useState(String(initial.capacity));
  const [status, setStatus] = useState<Status>("idle");
  const [custom, setCustom] = useState(schedule.custom);
  const cap = Number(capacity);
  const valid = Number.isInteger(cap) && cap >= 1 && cap <= 200;

  const save = async () => {
    if (!valid) return;
    setStatus("saving");
    try {
      await api.setClinicSchedule(partnerId, scheduleRows(open, cap));
      setCustom(true);
      setStatus("saved");
    } catch {
      setStatus("error");
    }
  };
  const reset = async () => {
    setStatus("saving");
    try {
      await api.setClinicSchedule(partnerId, []);
      setOpen(openState({ rows: [], custom: false }).open);
      setCapacity(String(DEFAULT_CAPACITY));
      setCustom(false);
      setStatus("reset");
    } catch {
      setStatus("error");
    }
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-[3.5rem_repeat(3,minmax(0,1fr))] items-center gap-2" role="group" aria-label={tap("sched.title", {}, lang)}>
        <span aria-hidden />
        {SLOTS.map((s) => (
          <span key={s} className="text-center text-sm font-medium text-muted-foreground">
            {tap(`sched.part.${s}`, {}, lang)}
          </span>
        ))}
        {WEEKDAYS.map((w) => (
          <div key={w} className="contents">
            <span className="text-sm font-medium">{tap(`sched.day.${w}`, {}, lang)}</span>
            {SLOTS.map((s) => {
              const on = open[key(w, s)];
              return (
                <button
                  key={s}
                  type="button"
                  role="switch"
                  aria-checked={on}
                  aria-label={`${tap(`sched.day.${w}`, {}, lang)} ${tap(`sched.part.${s}`, {}, lang)}`}
                  data-testid={`hours-${w}-${s}`}
                  onClick={() => {
                    setStatus("idle");
                    setOpen((o) => ({ ...o, [key(w, s)]: !o[key(w, s)] }));
                  }}
                  className={cn(
                    "min-h-12 rounded-xl border px-1 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-ring",
                    on ? "border-ok/40 bg-ok/15 text-ok" : "bg-secondary text-muted-foreground",
                  )}
                >
                  {on ? tap("sched.open", {}, lang) : tap("sched.shut", {}, lang)}
                </button>
              );
            })}
          </div>
        ))}
      </div>

      <div className="space-y-1">
        <label htmlFor="hours-capacity" className="text-sm font-medium">{tap("sched.cap", {}, lang)}</label>
        <input
          id="hours-capacity"
          type="number"
          inputMode="numeric"
          min={1}
          max={200}
          value={capacity}
          onChange={(e) => {
            setStatus("idle");
            setCapacity(e.target.value);
          }}
          className="block h-12 w-28 rounded-xl border bg-card px-3 text-base"
        />
        <p className="text-sm text-muted-foreground">{tap("sched.capHint", {}, lang)}</p>
      </div>

      <div className="flex flex-wrap gap-2">
        <Button className="h-12 rounded-2xl" disabled={!valid || status === "saving"} onClick={() => void save()}>
          {status === "saving" ? tap("sched.saving", {}, lang) : tap("sched.save", {}, lang)}
        </Button>
        <Button variant="outline" className="h-12 rounded-2xl" disabled={status === "saving" || !custom} onClick={() => void reset()}>
          {tap("sched.openAll", {}, lang)}
        </Button>
      </div>
      {!custom && status !== "reset" && <p className="text-sm text-muted-foreground">{tap("sched.openNow", {}, lang)}</p>}
      {status === "saved" && <p role="status" className="text-sm text-ok">{tap("sched.saved", {}, lang)}</p>}
      {status === "reset" && <p role="status" className="text-sm text-ok">{tap("sched.resetDone", {}, lang)}</p>}
      {status === "error" && <p role="alert" className="text-sm text-destructive">{tap("sched.error", {}, lang)}</p>}
    </div>
  );
}

/** "Your hours": which parts of the week a clinic takes appointment requests, and how many for each. */
export function ClinicScheduleCard({ partnerId }: { partnerId: string }) {
  const lang = useUiLang();
  const schedule = useClinicSchedule(partnerId);
  return (
    <section className="surface space-y-3 p-5" aria-label={tap("sched.title", {}, lang)} data-testid="clinic-hours">
      <h2 className="font-heading text-lg text-ink">{tap("sched.title", {}, lang)}</h2>
      <p className="text-sm text-muted-foreground">{tap("sched.intro", {}, lang)}</p>
      {schedule.status === "loading" && !schedule.data && <LoadingState rows={2} />}
      {schedule.data && <Editor partnerId={partnerId} schedule={schedule.data} />}
    </section>
  );
}
