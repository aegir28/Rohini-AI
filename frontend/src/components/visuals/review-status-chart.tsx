import type { ReviewStatus } from "@/lib/visuals/review-status";

interface Segment {
  label: string;
  value: number;
  /** A pattern as well as a colour, so the meaning does not depend on colour alone. */
  pattern: "solid" | "stripe" | "dots" | "empty";
  className: string;
}

function Bar({ title, segments, total }: { title: string; segments: Segment[]; total: number }) {
  const shown = segments.filter((s) => s.value > 0);
  return (
    <div className="space-y-2">
      <p className="text-sm font-medium">{title}</p>
      <div className="flex h-7 w-full overflow-hidden rounded-md border" role="img" aria-label={`${title}: ${shown.map((s) => `${s.value} ${s.label}`).join(", ")} of ${total}`}>
        {shown.map((s) => (
          <div
            key={s.label}
            style={{ width: `${(s.value / total) * 100}%` }}
            className={`${s.className} flex items-center justify-center text-xs font-medium`}
            title={`${s.value} ${s.label}`}
          >
            {s.pattern === "stripe" ? "///" : s.pattern === "dots" ? "···" : s.pattern === "empty" ? "–" : ""}
          </div>
        ))}
      </div>
      <ul className="grid gap-1 text-sm sm:grid-cols-2">
        {segments.map((s) => (
          <li key={s.label} className="flex items-center gap-2">
            <span aria-hidden className={`inline-block size-3 rounded-sm border ${s.className}`} />
            <span>{s.value} {s.label}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Review status and agreement. Every number is a count of real results; there is no score or percentage. */
export function ReviewStatusChart({ status }: { status: ReviewStatus }) {
  const { outcomes, stances } = status;
  if (!outcomes && !stances) return null;
  return (
    <div className="space-y-6" data-testid="review-status">
      {outcomes && (
        <Bar
          title={`Specialist reviews: ${outcomes.completed} of ${outcomes.asked} completed`}
          total={outcomes.asked}
          segments={[
            { label: "raised a serious concern", value: outcomes.materialConcern, pattern: "solid", className: "bg-amber-200" },
            { label: "raised a point to discuss", value: outcomes.discussionPoint, pattern: "stripe", className: "bg-amber-100" },
            { label: "needed more information", value: outcomes.needsInformation, pattern: "dots", className: "bg-muted" },
            { label: "found nothing to raise", value: outcomes.noMaterialConcern, pattern: "solid", className: "bg-primary/20" },
            { label: "did not complete (no review)", value: outcomes.notCompleted, pattern: "empty", className: "bg-background" },
          ]}
        />
      )}
      {stances && stances.total > 0 && (
        <Bar
          title={`Interim Doctor compared with ${stances.total} specialist findings`}
          total={stances.total}
          segments={[
            { label: "agreed", value: stances.agrees, pattern: "solid", className: "bg-primary/25" },
            { label: "partly agreed", value: stances.partiallyAgrees, pattern: "stripe", className: "bg-primary/10" },
            { label: "disagreed", value: stances.disagrees, pattern: "solid", className: "bg-amber-200" },
            { label: "went beyond the evidence", value: stances.unsupported, pattern: "stripe", className: "bg-amber-100" },
            { label: "not enough information", value: stances.insufficient, pattern: "dots", className: "bg-muted" },
          ]}
        />
      )}
      {status.notCompletedText && <p className="text-sm text-muted-foreground">{status.notCompletedText}</p>}
      {status.notCompletedNames && status.notCompletedNames.length > 0 && (
        <details className="text-sm">
          <summary className="cursor-pointer text-primary">Which reviews did not finish</summary>
          <p className="mt-1 text-muted-foreground">{status.notCompletedNames.join(", ")}</p>
        </details>
      )}
      <p className="text-xs text-muted-foreground">These are counts of actual reviews, not scores. More reviewers agreeing does not make a finding correct.</p>
    </div>
  );
}
