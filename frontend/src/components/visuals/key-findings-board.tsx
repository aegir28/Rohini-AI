import { AlertTriangle, CheckCircle2, HelpCircle } from "lucide-react";
import type { ReactNode } from "react";
import { EvidenceChip } from "@/components/medical/evidence-chip";
import type { FindingRow, KeyFindingsModel } from "@/lib/visuals/key-findings";

function Group({ title, hint, icon, rows, testId }: { title: string; hint: string; icon: ReactNode; rows: FindingRow[]; testId: string }) {
  if (!rows.length) return null;
  return (
    <section aria-label={title} data-testid={testId} className="space-y-2">
      <h4 className="flex items-center gap-2 font-medium">
        {icon}
        {title}
        <span className="text-xs font-normal text-muted-foreground">{hint}</span>
      </h4>
      <ul className="space-y-2">
        {rows.map((r) => (
          <li key={r.id} className="rounded-xl border bg-card p-3 text-sm">
            <p>
              {r.level && <span className="mr-2 rounded-full border px-2 py-0.5 text-xs">{r.level === "high" ? "Higher priority" : "Medium priority"}</span>}
              {r.text}
            </p>
            {r.why && <p className="mt-1 text-muted-foreground">{r.why}</p>}
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {r.evidenceIds.slice(0, 3).map((id) => (
                <EvidenceChip key={id} itemId={id} describes={r.text} />
              ))}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Documented facts, things worth attention and what is still unclear, kept apart and named in words (never colour only). */
export function KeyFindingsBoard({ model, onRetry, retryBusy }: { model: KeyFindingsModel; onRetry?: () => void; retryBusy?: boolean }) {
  const { documented, attention, unclear, reviews } = model;
  if (!documented.length && !attention.length && !unclear.length && !reviews) return null;
  const incomplete = reviews ? reviews.completed < reviews.asked : false;
  return (
    <div className="space-y-5" data-testid="key-findings">
      {reviews && (
        <p
          role="status"
          data-testid="review-completion"
          className={incomplete ? "rounded-xl border border-watch/50 bg-uncertain-soft p-3 text-sm text-foreground" : "text-sm text-muted-foreground"}
        >
          {reviews.completed} of {reviews.asked} specialist reviews completed.
          {incomplete && reviews.incomplete.length > 0 ? ` Not completed: ${reviews.incomplete.join(", ")}. They are not counted as reviews.` : ""}
          {incomplete && onRetry && (
            <>
              {" "}
              <button type="button" onClick={onRetry} disabled={retryBusy} className="font-medium underline underline-offset-4 disabled:opacity-60">
                {retryBusy ? "Starting…" : "Run the review again"}
              </button>
            </>
          )}
        </p>
      )}
      <div className="grid gap-5 md:grid-cols-3">
        <Group title="Documented" hint="what your records say" icon={<CheckCircle2 aria-hidden className="size-4 text-primary" />} rows={documented} testId="findings-documented" />
        <Group title="Needs attention" hint="and why" icon={<AlertTriangle aria-hidden className="size-4 text-watch" />} rows={attention} testId="findings-attention" />
        <Group title="Still unclear" hint="what could change the picture" icon={<HelpCircle aria-hidden className="size-4 text-muted-foreground" />} rows={unclear} testId="findings-unclear" />
      </div>
    </div>
  );
}
