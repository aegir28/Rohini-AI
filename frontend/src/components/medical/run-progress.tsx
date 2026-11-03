"use client";

import { Check } from "lucide-react";
import type { AnalysisRun } from "@/domain/types";
import { ReviewAnimation } from "./review-animation";
import { t, tr } from "@/i18n";

/** What a person is told about a review. Derived from the run's own status only, so it never invents progress. */
export type PublicReviewState = "in_progress" | "ready" | "ready_with_gaps" | "needs_attention";

export function publicReviewState(run: Pick<AnalysisRun, "status">): PublicReviewState {
  switch (run.status) {
    case "complete":
      return "ready";
    case "partial":
      return "ready_with_gaps";
    case "failed":
      return "needs_attention";
    default:
      return "in_progress";
  }
}

export const TAKING_LONGER = "Your review is taking a little longer than usual. We’ll have it ready shortly.";

/**
 * The review screen. While it runs (and when a run stopped and is being continued) there is only the calm animation
 * and one short line: no steps, no specialist names, no retries, no skips, no errors and no percentages. Those stay in
 * the server logs and the administrator's view. A finished review says only that the report is ready.
 */
export function RunProgress({ run }: { run: Pick<AnalysisRun, "status"> }) {
  const state = publicReviewState(run);
  if (state === "ready" || state === "ready_with_gaps") {
    return (
      <div role="status" aria-live="polite" aria-label={t("run.status")} className="flex items-center gap-3">
        <span className="grid size-9 shrink-0 place-items-center rounded-full bg-primary text-primary-foreground">
          <Check aria-hidden className="size-5" />
        </span>
        <p className="text-xl leading-7">{t("run.reportReady")}</p>
      </div>
    );
  }
  return (
    <div aria-live="polite" aria-label={t("run.status")}>
      <ReviewAnimation />
      {state === "needs_attention" && <p className="mt-1 text-center text-sm text-muted-foreground">{tr(TAKING_LONGER)}</p>}
    </div>
  );
}
