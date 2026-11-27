import type { Lang } from "@/domain/case-report";
import type { AvailabilityWindow, BookingSettings, ClinicBooking, ClinicBrief, ClinicRole, VisitStatus } from "@/domain/visit-clinic";

/**
 * Pure rules for the clinic screens: India time, the queue, the day and week views, insights, patients, the slot
 * preview and who may do what. No React, no network, so every rule is tested directly.
 */
export const IST_OFFSET_MS = 5.5 * 3_600_000;
const HOUR = 3_600_000;
const LOCALES: Record<Lang, string> = { en: "en-IN", hi: "hi-IN", hinglish: "en-IN" };

/** The India-time calendar day (YYYY-MM-DD) of an instant. */
export function istDay(at: number | string): string {
  const ms = typeof at === "string" ? Date.parse(at) : at;
  return new Date(ms + IST_OFFSET_MS).toISOString().slice(0, 10);
}
/** Day shifted by whole days (works on a YYYY-MM-DD key). */
export function addDays(day: string, n: number): string {
  return new Date(Date.parse(`${day}T00:00:00Z`) + n * 86_400_000).toISOString().slice(0, 10);
}
/** 0 = Monday ... 6 = Sunday, for a YYYY-MM-DD key. */
export function weekdayOf(day: string): number {
  return (new Date(`${day}T00:00:00Z`).getUTCDay() + 6) % 7;
}
export function istTime(iso: string, lang: Lang = "en"): string {
  return new Intl.DateTimeFormat(LOCALES[lang], { timeZone: "Asia/Kolkata", hour: "numeric", minute: "2-digit", hour12: true }).format(new Date(iso));
}
export function istDayLabel(day: string, lang: Lang = "en"): string {
  return new Intl.DateTimeFormat(LOCALES[lang], { timeZone: "UTC", weekday: "short", day: "numeric", month: "short" }).format(new Date(`${day}T00:00:00Z`));
}
export function istWeekdayShort(day: string, lang: Lang = "en"): string {
  return new Intl.DateTimeFormat(LOCALES[lang], { timeZone: "UTC", weekday: "short" }).format(new Date(`${day}T00:00:00Z`));
}
export function istWhen(iso: string, lang: Lang = "en"): string {
  return `${istDayLabel(istDay(iso), lang)}, ${istTime(iso, lang)}`;
}

const ENDED: VisitStatus[] = ["declined", "cancelled_by_patient", "cancelled_by_clinic", "expired", "completed", "no_show"];
export const isFinal = (s: VisitStatus) => ENDED.includes(s);
/** A waiting request whose time to answer has not passed (the server also reads an overdue one as expired at once). */
export const isWaiting = (b: ClinicBooking, now: number) => b.status === "requested" && Date.parse(b.expiresAt) > now;

/** Waiting requests, soonest slot first. */
export function queue(bookings: ClinicBooking[], now: number): ClinicBooking[] {
  return bookings.filter((b) => isWaiting(b, now)).sort((a, b) => Date.parse(a.slotStart) - Date.parse(b.slotStart));
}

/** Today's appointments (confirmed, or already marked), in time order. */
export function todaysAppointments(bookings: ClinicBooking[], now: number): ClinicBooking[] {
  const today = istDay(now);
  return bookings.filter((b) => ["confirmed", "completed", "no_show"].includes(b.status) && istDay(b.slotStart) === today).sort((a, b) => Date.parse(a.slotStart) - Date.parse(b.slotStart));
}
/** "Came / Did not come" can be marked once the slot has begun (the server refuses earlier). */
export const canMarkAttendance = (b: ClinicBooking, now: number) => b.status === "confirmed" && Date.parse(b.slotStart) <= now;

export interface WeekDay {
  day: string;
  confirmed: number;
  proposed: number;
}
/** The next seven India-time days, each with how many confirmed bookings it holds. */
export function weekStrip(bookings: ClinicBooking[], now: number): WeekDay[] {
  const today = istDay(now);
  return Array.from({ length: 7 }, (_, i) => {
    const day = addDays(today, i);
    const of = bookings.filter((b) => istDay(b.slotStart) === day);
    return { day, confirmed: of.filter((b) => b.status === "confirmed").length, proposed: of.filter((b) => b.status === "proposed_other_time" || b.status === "requested").length };
  });
}

/** Bookings that hold a slot on `day`, in time order (the calendar). */
export function bookingsOnDay(bookings: ClinicBooking[], day: string): ClinicBooking[] {
  return bookings.filter((b) => ["requested", "proposed_other_time", "confirmed", "completed", "no_show"].includes(b.status) && istDay(b.slotStart) === day).sort((a, b) => Date.parse(a.slotStart) - Date.parse(b.slotStart));
}

export interface Insights {
  requests: number;
  answeredInTime: number;
  unanswered: number;
  cancelled: number;
  noShows: number;
}
/**
 * Counts for the current India-time month, nothing more: no time-saved claim, no ranking. "Answered in time" means the
 * clinic confirmed, declined or proposed within its own promised answer time. "Unanswered" means no clinic answer at all.
 */
export function insights(bookings: ClinicBooking[], expiryHours: number, now: number): Insights {
  const month = istDay(now).slice(0, 7);
  const mine = bookings.filter((b) => istDay(b.createdAt).slice(0, 7) === month);
  return {
    requests: mine.length,
    answeredInTime: mine.filter((b) => b.answeredAt && Date.parse(b.answeredAt) - Date.parse(b.createdAt) <= expiryHours * HOUR).length,
    unanswered: mine.filter((b) => !b.answeredAt && (b.status === "expired" || isWaiting(b, now))).length,
    cancelled: mine.filter((b) => b.status === "cancelled_by_patient" || b.status === "cancelled_by_clinic").length,
    noShows: mine.filter((b) => b.status === "no_show").length,
  };
}

/** The share of the promised answer time after which we gently remind the clinic. The server expires a request at the promised time, so waiting "longer" is never visible; we nudge when half is used. */
export const NUDGE_FRACTION = 0.5;
export function waitingTooLong(bookings: ClinicBooking[], expiryHours: number, now: number): number {
  return queue(bookings, now).filter((b) => now - Date.parse(b.createdAt) >= expiryHours * HOUR * NUDGE_FRACTION).length;
}

export interface PatientRow {
  key: string;
  name: string;
  age?: number;
  sex?: string;
  lastVisit?: string;
  status: VisitStatus;
  history: ClinicBooking[];
  /** The newest booking decides: "withdrawn" when the patient shared a brief and the access is gone. */
  access: "brief" | "withdrawn" | "not_shared";
  blocked: boolean;
}
/** People who have booked here, by the name as shared. Requests with no shared name are counted, not listed. */
export function patientsFrom(bookings: ClinicBooking[]): { rows: PatientRow[]; withoutName: number } {
  const groups = new Map<string, ClinicBooking[]>();
  let withoutName = 0;
  for (const b of bookings) {
    if (!b.patientName) {
      withoutName++;
      continue;
    }
    const key = `${b.patientName.trim().toLowerCase()}|${b.patientSex ?? ""}`;
    groups.set(key, [...(groups.get(key) ?? []), b]);
  }
  const rows = [...groups.entries()].map(([key, list]) => {
    const history = [...list].sort((a, b) => Date.parse(b.slotStart) - Date.parse(a.slotStart));
    const latest = history[0];
    const visits = history.filter((b) => b.status === "completed");
    return {
      key,
      name: latest.patientName ?? "",
      age: latest.patientAge,
      sex: latest.patientSex,
      lastVisit: visits[0]?.slotStart,
      status: latest.status,
      history,
      access: !latest.shareBrief ? ("not_shared" as const) : latest.linkId ? ("brief" as const) : ("withdrawn" as const),
      blocked: latest.patientBlocked,
    };
  });
  return { rows: rows.sort((a, b) => Date.parse(b.history[0].slotStart) - Date.parse(a.history[0].slotStart)), withoutName };
}
export function searchPatients(rows: PatientRow[], q: string): PatientRow[] {
  const needle = q.trim().toLowerCase();
  return needle ? rows.filter((r) => r.name.toLowerCase().includes(needle)) : rows;
}

export const firstName = (name?: string) => (name ? name.trim().split(/\s+/)[0] : undefined);

/** Up to three short lines of the brief for the queue card. The words are the patient's records as written. */
export function previewLines(brief: ClinicBrief, labels: { reason: string; medicines: string; question: string }): string[] {
  const lines: string[] = [];
  if (brief.reason.length) lines.push(`${labels.reason}: ${brief.reason.join(", ")}`);
  if (brief.medicines.length) lines.push(`${labels.medicines}: ${brief.medicines.slice(0, 3).join(", ")}`);
  if (brief.questions.length) lines.push(`${labels.question}: ${brief.questions[0]}`);
  return lines.slice(0, 3);
}

/** What each role may do (the server enforces it; this only hides what would be refused). */
export type Capability = "answer" | "settings" | "block" | "team";
export function can(role: ClinicRole | undefined, what: Capability): boolean {
  if (!role) return false;
  if (what === "answer") return true;
  if (what === "team") return role === "owner";
  return role === "owner" || role === "doctor";
}

// ---- availability: the live preview of the slots patients will see ----------------------------------------------------

export interface Preset {
  id: string;
  windows: AvailabilityWindow[];
  slotMinutes: BookingSettings["slotMinutes"];
}
const days = (list: number[], ranges: [string, string][]): AvailabilityWindow[] => list.flatMap((weekday) => ranges.map(([start, end]) => ({ weekday, start, end })));
export const PRESETS: Preset[] = [
  { id: "monSat2", slotMinutes: 15, windows: days([0, 1, 2, 3, 4, 5], [["10:00", "13:00"], ["17:00", "20:00"]]) },
  { id: "monFri1", slotMinutes: 30, windows: days([0, 1, 2, 3, 4], [["09:00", "17:00"]]) },
  { id: "everyMorning", slotMinutes: 20, windows: days([0, 1, 2, 3, 4, 5, 6], [["09:00", "13:00"]]) },
];

const toMin = (hhmm: string) => Number(hhmm.slice(0, 2)) * 60 + Number(hhmm.slice(3, 5));
export const toHHMM = (m: number) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;

/** A window must end after it starts, and windows of one day must not overlap (the server answers 422 otherwise). */
export function windowProblems(windows: AvailabilityWindow[]): string[] {
  const problems: string[] = [];
  if (windows.length > 28) problems.push("tooMany");
  if (windows.some((w) => toMin(w.end) <= toMin(w.start))) problems.push("order");
  for (let d = 0; d < 7; d++) {
    const list = windows.filter((w) => w.weekday === d).sort((a, b) => toMin(a.start) - toMin(b.start));
    if (list.some((w, i) => i > 0 && toMin(w.start) < toMin(list[i - 1].end))) problems.push("overlap");
  }
  return [...new Set(problems)];
}

/** The slot start times ("HH:MM") a weekday's windows give with this slot length. */
export function slotTimes(windows: AvailabilityWindow[], weekday: number, slotMinutes: number): string[] {
  const out: string[] = [];
  for (const w of windows.filter((x) => x.weekday === weekday).sort((a, b) => toMin(a.start) - toMin(b.start))) {
    for (let t = toMin(w.start); t + slotMinutes <= toMin(w.end); t += slotMinutes) out.push(toHHMM(t));
  }
  return out;
}

export interface DayPreview {
  day: string;
  closed: boolean;
  times: string[];
}
/** What a patient would be offered for each of the next `count` days: closed days offer none, today only after the least-notice time. */
export function slotPreview(windows: AvailabilityWindow[], s: Pick<BookingSettings, "slotMinutes" | "horizonDays" | "minNoticeMinutes">, closed: string[], now: number, count = 7): DayPreview[] {
  const today = istDay(now);
  return Array.from({ length: Math.min(count, s.horizonDays) }, (_, i) => {
    const day = addDays(today, i);
    const isClosed = closed.includes(day);
    const times = isClosed ? [] : slotTimes(windows, weekdayOf(day), s.slotMinutes).filter((t) => Date.parse(`${day}T${t}:00+05:30`) >= now + s.minNoticeMinutes * 60_000);
    return { day, closed: isClosed, times };
  });
}
