import { CircleAlert, LoaderCircle, Check } from "lucide-react";
import type { AnalysisRun } from "@/domain/types";
import { cn } from "@/lib/utils";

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

const COPY: Record<PublicReviewState, { title: string; body: string }> = {
  in_progress: { title: "Review in progress", body: "We’re working on your report. You can leave this page. We’ll keep going." },
  ready: { title: "Report ready", body: "Your report is ready to read." },
  ready_with_gaps: { title: "Report ready, with some gaps", body: "Some information was missing. We’ve noted it wherever it matters." },
  needs_attention: { title: "We couldn’t finish your review", body: "Nothing was lost. You can try again." },
};

/**
 * One calm, truthful status. The internal steps, specialist passes and document handling stay out of sight (they
 * remain in the protected backend trace). "Report ready" shows only when the run itself says it finished.
 */
export function RunProgress({ run }: { run: AnalysisRun }) {
  const state = publicReviewState(run);
  const { title, body } = COPY[state];
  return (
    <div role="status" aria-live="polite" aria-label="Review status" className="flex items-start gap-4">
      <span
        className={cn(
          "grid size-9 shrink-0 place-items-center rounded-full",
          state === "needs_attention" ? "bg-urgent text-white" : state === "ready_with_gaps" ? "bg-uncertain-soft text-uncertain ring-1 ring-uncertain/40" : "bg-primary text-primary-foreground",
        )}
      >
        {state === "in_progress" ? (
          <LoaderCircle aria-hidden className="size-5 animate-spin motion-reduce:animate-none" />
        ) : state === "ready" ? (
          <Check aria-hidden className="size-5" />
        ) : (
          <CircleAlert aria-hidden className="size-5" />
        )}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-xl leading-7">{title}</p>
        <p className="mt-1 text-muted-foreground">{body}</p>
      </div>
    </div>
  );
}
