"use client";

import { useRef } from "react";
import { useReducedMotion } from "framer-motion";
import type { Lang } from "@/domain/case-report";
import { ta } from "@/i18n/app-text";
import { cn } from "@/lib/utils";

/** The bar's fill, 0..100, from the backend's own progress (never from a timer). Out-of-range or missing values are safe. */
export function barPercent(progress: number): number {
  const p = Number.isFinite(progress) ? Math.min(1, Math.max(0, progress)) : 0;
  return Math.round(p * 100);
}

/**
 * A bar that only ever moves forward while one review runs. The backend's progress is the share of finished stages,
 * so a later reading can briefly be lower (a stage restarted); showing that would look like the review went backwards.
 * A new review (a different start time) starts from its own progress again.
 */
export function useForwardOnly(percent: number, runKey: string | undefined): number {
  const seen = useRef<{ key: string | undefined; max: number }>({ key: runKey, max: 0 });
  if (seen.current.key !== runKey) seen.current = { key: runKey, max: 0 };
  seen.current.max = Math.max(seen.current.max, percent);
  return seen.current.max;
}

/**
 * The progress bar of the wait screen. It shows the real progress and nothing else: no number, no step, no name.
 * The value is available to screen readers as a standard progress bar. A soft sheen moves along the filled part so a
 * long stage never looks frozen; with reduced motion the bar simply changes width, with no animation at all.
 */
export function ReviewProgressBar({ progress, runKey, lang }: { progress: number; runKey?: string; lang: Lang }) {
  const reduced = useReducedMotion();
  const percent = useForwardOnly(barPercent(progress), runKey);
  return (
    <div
      role="progressbar"
      aria-label={ta("wait.progress", {}, lang)}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={percent}
      data-testid="review-progress"
      data-percent={percent}
      className="h-2.5 w-full overflow-hidden rounded-full bg-border/60"
    >
      <div
        className={cn("relative h-full overflow-hidden rounded-full bg-star", !reduced && "transition-[width] duration-700 ease-out")}
        style={{ width: `${percent}%` }}
      >
        {!reduced && percent > 0 && (
          <span
            aria-hidden
            className="absolute inset-y-0 left-0 w-1/3 bg-gradient-to-r from-transparent via-white/45 to-transparent"
            style={{ animation: "progress-sheen 2.4s ease-in-out infinite" }}
          />
        )}
      </div>
    </div>
  );
}

const RING_R = 72;
const RING_C = 2 * Math.PI * RING_R;
/** The four stages the wait screen names. Each owns a quarter of the backend's progress. */
export const STAGE_COUNT = 4;
export const stageIndex = (percent: number): number => Math.min(STAGE_COUNT - 1, Math.floor(percent / (100 / STAGE_COUNT)));
/** How full stage `i` is, 0..100, for a bar of STAGE_COUNT equal segments. */
export const segmentFill = (percent: number, i: number): number => Math.max(0, Math.min(100, (percent - i * (100 / STAGE_COUNT)) * STAGE_COUNT));

/**
 * The review's progress as a large ring with the percentage in the middle, a four-segment bar underneath and one line
 * naming the stage. The value is the backend's own progress (forward only), never a timer. It is announced once, as a
 * standard progress bar; the segments and the number are decoration for the same value.
 */
export function ReviewProgressRing({ progress, runKey, lang }: { progress: number; runKey?: string; lang: Lang }) {
  const reduced = useReducedMotion();
  const percent = useForwardOnly(barPercent(progress), runKey);
  const stage = stageIndex(percent);
  const move = reduced ? undefined : "transition-[stroke-dashoffset,width] duration-700 ease-out";
  return (
    <div
      role="progressbar"
      aria-label={ta("wait.progress", {}, lang)}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={percent}
      aria-valuetext={`${percent}%, ${ta(`wait.stage.${stage + 1}`, {}, lang)}`}
      data-testid="review-progress"
      data-percent={percent}
      className="flex w-full flex-col items-center gap-5"
    >
      <div aria-hidden className="relative size-[168px]">
        <svg viewBox="0 0 168 168" className="size-full -rotate-90">
          <circle cx="84" cy="84" r={RING_R} fill="none" strokeWidth={12} className="stroke-card-raised" />
          <circle
            cx="84"
            cy="84"
            r={RING_R}
            fill="none"
            strokeWidth={12}
            strokeLinecap="round"
            strokeDasharray={RING_C}
            strokeDashoffset={RING_C * (1 - percent / 100)}
            className={cn("stroke-primary", move)}
          />
        </svg>
        <div className="tabular absolute inset-0 grid place-items-center text-5xl font-semibold tracking-tight text-ink">
          <span className="flex items-start">
            {percent}
            <span className="mt-3 text-xl">%</span>
          </span>
        </div>
      </div>
      <div aria-hidden className="grid w-full grid-cols-4 gap-1.5">
        {Array.from({ length: STAGE_COUNT }, (_, i) => (
          <div key={i} className="h-2 overflow-hidden rounded-full bg-card-raised">
            <div className={cn("h-full rounded-full bg-primary", move)} style={{ width: `${segmentFill(percent, i)}%` }} />
          </div>
        ))}
      </div>
      <p aria-hidden className="self-start text-sm font-medium text-muted-foreground">{ta(`wait.stage.${stage + 1}`, {}, lang)}…</p>
    </div>
  );
}
