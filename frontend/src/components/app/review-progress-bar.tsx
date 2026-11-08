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
