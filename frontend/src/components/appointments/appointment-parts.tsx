import type { AppointmentStatus, Slot } from "@/domain/appointments";
import type { Lang } from "@/domain/case-report";
import { tap } from "@/i18n/appointments-text";
import { cn } from "@/lib/utils";

const LOCALES: Record<Lang, string> = { en: "en-IN", hi: "hi-IN", hinglish: "en-IN" };

/** "Sat, 21 Nov" for a plain date, in the person's own language. */
export function dayLabel(date: string, lang: Lang): string {
  const [y, m, d] = date.split("-").map(Number);
  return new Intl.DateTimeFormat(LOCALES[lang], { weekday: "short", day: "numeric", month: "short" }).format(new Date(y!, m! - 1, d));
}

export function slotLabel(slot: Slot, lang: Lang): string {
  return tap(`appt.slot.${slot}`, {}, lang);
}

const TONE: Record<AppointmentStatus, string> = {
  requested: "bg-secondary text-secondary-foreground",
  confirmed: "bg-ok/15 text-ok",
  declined: "bg-destructive/10 text-destructive",
  cancelled: "bg-secondary text-muted-foreground",
  expired: "bg-secondary text-muted-foreground",
};

export function StatusPill({ status, lang }: { status: AppointmentStatus; lang: Lang }) {
  return (
    <span className={cn("inline-flex rounded-full px-2.5 py-0.5 text-sm font-medium", TONE[status])} data-testid="appt-status">
      {tap(`appt.status.${status}`, {}, lang)}
    </span>
  );
}
