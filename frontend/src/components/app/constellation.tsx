"use client";

import { useEffect, useState } from "react";
import { useReducedMotion } from "framer-motion";
import type { Lang } from "@/domain/case-report";
import { ta } from "@/i18n/app-text";
import { isSlow, litStars } from "@/lib/app/ui-logic";
import { ReviewProgressRing } from "./review-progress-bar";
import { cn } from "@/lib/utils";

export type ConstellationState = "forming" | "slow" | "complete" | "failed";

/** Seven points joined in order, like the stars of the Rohini nakshatra. Fixed, so the shape is always the same. */
const POINTS: [number, number][] = [
  [28, 148],
  [70, 98],
  [118, 124],
  [160, 66],
  [206, 92],
  [250, 40],
  [292, 70],
];

/**
 * The wait for a review: a constellation that draws itself. A star lights for real progress from the backend, never on
 * a timer, and the last star completes the shape when the report arrives. Nothing here names a step or counts anything.
 * With reduced motion the stars simply change state, with no fade or pulse.
 */
export function Constellation({ lit, state, lang }: { lit: number; state: ConstellationState; lang: Lang }) {
  const reduced = useReducedMotion();
  const done = state === "complete";
  const failed = state === "failed";
  return (
    <svg
      role="img"
      viewBox="0 0 320 180"
      aria-label={ta(done ? "report.title" : "wait.title", {}, lang)}
      data-testid="constellation"
      data-state={state}
      data-lit={lit}
      className="h-auto w-full max-w-sm"
    >
      {POINTS.slice(0, -1).map(([x, y], i) => {
        const [nx, ny] = POINTS[i + 1];
        // A line is drawn once both of its stars are lit.
        const on = lit > i + 1 || done;
        return (
          <line
            key={i}
            x1={x}
            y1={y}
            x2={nx}
            y2={ny}
            strokeLinecap="round"
            strokeWidth={2}
            className={cn(on ? "stroke-star/70" : "stroke-border", !reduced && "transition-[stroke] duration-700")}
            strokeDasharray={on ? undefined : "3 6"}
          />
        );
      })}
      {POINTS.map(([x, y], i) => {
        const on = i < lit || done;
        const current = !done && !failed && i === lit;
        return (
          <g key={i} data-star={on ? "lit" : current ? "next" : "dim"}>
            {on && <circle cx={x} cy={y} r={11} className="fill-star/20" />}
            <circle
              cx={x}
              cy={y}
              r={on ? 6 : 4.5}
              className={cn(on ? "fill-star" : "fill-card stroke-border-strong", !on && "stroke-[1.5]", current && !reduced && "animate-pulse")}
            />
          </g>
        );
      })}
    </svg>
  );
}

/**
 * The whole "review in progress" screen: a progress ring with the real percentage, a four-stage bar, and the time.
 * A failed review says so calmly and offers Try again; the credit is back.
 */
export function ReviewWait({
  progress,
  startedAt,
  failed,
  lang,
  onRetry,
}: {
  /** The backend's progress, 0..1. */
  progress: number;
  startedAt?: string;
  failed?: boolean;
  lang: Lang;
  onRetry?: () => void;
}) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (failed) return;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [failed]);

  const state: ConstellationState = failed ? "failed" : isSlow(startedAt, now) ? "slow" : "forming";
  const lit = litStars(progress, failed ? "failed" : "running");

  if (failed) {
    return (
      <div role="alert" className="space-y-4 rounded-xl border border-urgent/40 bg-urgent-soft p-5" data-testid="review-failed">
        <Constellation lit={lit} state="failed" lang={lang} />
        <p className="text-lg text-urgent">{ta("state.reviewFailed", {}, lang)}</p>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex h-12 items-center rounded-full bg-primary px-6 text-base font-medium text-primary-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          >
            {ta("state.tryAgain", {}, lang)}
          </button>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-4 rounded-[20px] border bg-card p-5" data-testid="review-wait">
      <ReviewProgressRing progress={progress} runKey={startedAt} lang={lang} />
      <div role="status" aria-live="polite" className="space-y-1">
        <p className="text-sm text-muted-foreground">{ta("wait.time", {}, lang)}</p>
        {state === "slow" && <p className="text-sm text-muted-foreground">{ta("state.slow", {}, lang)}</p>}
      </div>
    </div>
  );
}
