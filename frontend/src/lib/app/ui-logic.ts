import type { Flag, ContentKind } from "@/domain/types";

/** The six labels that tell people how sure each line is (app spec, "Finding labels"). */
export type FindingLabel = "fact" | "interpretation" | "uncertain" | "missing" | "differ" | "urgent";
export const FINDING_LABELS: readonly FindingLabel[] = ["fact", "interpretation", "uncertain", "missing", "differ", "urgent"];

/**
 * Which of the six labels a report line carries. A flag decides first (the report already says when a line is uncertain,
 * has something missing or has specialists who differ); otherwise a reasoned view is an interpretation and everything
 * read from the records or a reference is a fact. "urgent" is never guessed here: it comes only from the report's own
 * urgent note.
 */
export function findingLabel(item: { kind: ContentKind; flag?: Flag }): FindingLabel {
  if (item.flag === "disagreement") return "differ";
  if (item.flag === "missing") return "missing";
  if (item.flag === "uncertain") return "uncertain";
  return item.kind === "interpretation" ? "interpretation" : "fact";
}

/** The constellation: how many stars are lit for the backend's own progress (0..1). Never lit by a timer. */
export const STAR_COUNT = 7;
export function litStars(progress: number, state: "running" | "complete" | "failed"): number {
  if (state === "complete") return STAR_COUNT;
  const p = Number.isFinite(progress) ? Math.min(1, Math.max(0, progress)) : 0;
  // The last star belongs to the finished report, so a running review lights at most STAR_COUNT - 1.
  return Math.min(STAR_COUNT - 1, Math.floor(p * STAR_COUNT));
}

/** "Taking a little longer. Still working." after this long without a result. */
export const SLOW_AFTER_MS = 4 * 60 * 1000;
export function isSlow(startedAt: string | undefined, now: number): boolean {
  if (!startedAt) return false;
  const t = Date.parse(startedAt);
  return Number.isFinite(t) && now - t > SLOW_AFTER_MS;
}

/** "While you wait" tips change every 15 seconds. */
export const TIP_EVERY_MS = 15_000;
export function tipIndex(elapsedMs: number, count: number): number {
  if (count <= 0) return 0;
  return Math.floor(Math.max(0, elapsedMs) / TIP_EVERY_MS) % count;
}

const sameDay = (a: Date, b: Date) => a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();

/** Cases by date for the drawer: today's first, then everything earlier, each newest first. */
export function groupByDay<T extends { updatedAt: string }>(cases: T[], now: Date): { today: T[]; earlier: T[] } {
  const sorted = [...cases].sort((a, b) => Date.parse(b.updatedAt) - Date.parse(a.updatedAt));
  return {
    today: sorted.filter((c) => sameDay(new Date(c.updatedAt), now)),
    earlier: sorted.filter((c) => !sameDay(new Date(c.updatedAt), now)),
  };
}

/** The questions for the doctor as one numbered list that can be copied or sent. */
export function questionsText(heading: string, questions: string[]): string {
  return [heading, "", ...questions.map((q, i) => `${i + 1}. ${q}`)].join("\n");
}

export const whatsappHref = (text: string) => `https://wa.me/?text=${encodeURIComponent(text)}`;
