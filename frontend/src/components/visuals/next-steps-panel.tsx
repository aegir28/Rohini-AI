import type { NextSteps } from "@/lib/visuals/next-steps";

export function NextStepsPanel({ steps }: { steps: NextSteps }) {
  if (!steps.questions.length && !steps.warnings.length) return null;
  return (
    <div className="space-y-4" data-testid="next-steps">
      {steps.warnings.map((w) => (
        <div
          key={w.id}
          role={w.urgency === "urgent_review" ? "alert" : "note"}
          className="rounded-xl border border-watch/50 bg-uncertain-soft p-4 text-sm text-foreground"
        >
          <p className="font-medium">{w.urgency === "urgent_review" ? "Please speak to a doctor soon about this" : "Worth raising with a doctor soon"}</p>
          <p>{w.text}</p>
          <p className="mt-1 text-xs">Raised by the AI Interim Doctor from your records. It is not a diagnosis.</p>
        </div>
      ))}
      {steps.questions.length > 0 && (
        <div>
          <p className="mb-2 text-sm font-medium">Questions worth asking</p>
          <ol className="list-decimal space-y-1.5 pl-5 text-sm">
            {steps.questions.map((q) => <li key={q.id}>{q.text}</li>)}
          </ol>
        </div>
      )}
    </div>
  );
}
