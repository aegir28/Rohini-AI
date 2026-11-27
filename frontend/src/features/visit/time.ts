import type { Lang } from "@/domain/case-report";
import type { VisitSlot } from "@/domain/visit-patient";
import { tvp } from "@/i18n/visit-patient-text";

/** All times are real instants shown in India time (UTC+05:30, no daylight saving). */
export const TZ = "Asia/Kolkata";
const IST_MS = 5.5 * 3600_000;
const LOCALES = { en: "en-IN", hi: "hi-IN", hinglish: "en-IN" } as const;

/** The India-time calendar date (YYYY-MM-DD) of an instant. */
export function istDay(iso: string): string {
  const d = new Date(new Date(iso).getTime() + IST_MS);
  return d.toISOString().slice(0, 10);
}

/** "10:30 AM" in India time. */
export function istTime(iso: string): string {
  const d = new Date(new Date(iso).getTime() + IST_MS);
  const h = d.getUTCHours();
  const m = String(d.getUTCMinutes()).padStart(2, "0");
  const h12 = h % 12 === 0 ? 12 : h % 12;
  return `${h12}:${m} ${h < 12 ? "AM" : "PM"}`;
}

/** "Mon, 1 Dec" in the person's language. */
export function dayLabel(day: string, lang: Lang, now = Date.now()): string {
  const today = istDay(new Date(now).toISOString());
  const tomorrow = istDay(new Date(now + 24 * 3600_000).toISOString());
  if (day === today) return tvp("slot.today", {}, lang);
  if (day === tomorrow) return tvp("slot.tomorrow", {}, lang);
  return new Intl.DateTimeFormat(LOCALES[lang], { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(`${day}T12:00:00Z`));
}

/** "Tomorrow, 10:30 AM" or "Mon, 1 Dec, 10:30 AM". */
export function whenLabel(iso: string, lang: Lang, now = Date.now()): string {
  return `${dayLabel(istDay(iso), lang, now)}, ${istTime(iso)}`;
}

/** A longer date for "until": "1 Dec 2026". */
export function dateLabel(iso: string, lang: Lang): string {
  return new Intl.DateTimeFormat(LOCALES[lang], { day: "numeric", month: "short", year: "numeric", timeZone: TZ }).format(new Date(iso));
}

/** Slots grouped by India-time day, in time order. */
export function groupByDay(slots: VisitSlot[]): { day: string; slots: VisitSlot[] }[] {
  const sorted = [...slots].sort((a, b) => new Date(a.start).getTime() - new Date(b.start).getTime());
  const out: { day: string; slots: VisitSlot[] }[] = [];
  for (const s of sorted) {
    const day = istDay(s.start);
    const last = out[out.length - 1];
    if (last && last.day === day) last.slots.push(s);
    else out.push({ day, slots: [s] });
  }
  return out;
}

const icsStamp = (iso: string) => new Date(iso).toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
const icsText = (s: string) => s.replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,").replace(/\r?\n/g, "\\n");

/** A calendar file made in the browser: one event, no network. UTC times, so every calendar app reads it the same. */
export function buildIcs(b: { id: string; clinicLabel: string; slotStart: string; slotEnd: string; address?: string }, lang: Lang, now = new Date()): string {
  return [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Rohini AI//Booking//EN",
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
    "BEGIN:VEVENT",
    `UID:${b.id}@rohini.ai`,
    `DTSTAMP:${icsStamp(now.toISOString())}`,
    `DTSTART:${icsStamp(b.slotStart)}`,
    `DTEND:${icsStamp(b.slotEnd)}`,
    `SUMMARY:${icsText(tvp("ics.summary", { clinic: b.clinicLabel }, lang))}`,
    `DESCRIPTION:${icsText(tvp("ics.desc", {}, lang))}`,
    `LOCATION:${icsText(b.address ? `${b.clinicLabel}, ${b.address}` : b.clinicLabel)}`,
    "END:VEVENT",
    "END:VCALENDAR",
    "",
  ].join("\r\n");
}

/** Hand the .ics text to the browser as a download. */
export function downloadIcs(text: string, filename = "appointment.ics"): void {
  const url = URL.createObjectURL(new Blob([text], { type: "text/calendar;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
