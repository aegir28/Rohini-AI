"use client";

import { useState } from "react";
import { FileText } from "lucide-react";
import Link from "next/link";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import type { Badge, Evidence } from "@/domain/case-report";
import { cn } from "@/lib/utils";
import { label, useCaseReportCtx } from "./context";

const SOURCE_TEXT: Record<Evidence["source"], string> = {
  explicit: "Written in the document",
  derived: "Worked out by SevoAI from the records",
  ai_observed: "AI observation",
  user_reported: "Reported by you",
};

/** The small marker that says how sure a statement is. Colour is never the only signal: it always has words. */
export function BadgePill({ badge }: { badge: Badge }) {
  const { report, lang } = useCaseReportCtx();
  if (!badge) return null;
  const key = badge === "ai_observation" ? "ai_badge" : badge === "user_reported" ? "user_badge" : "uncertain_badge";
  return (
    <span
      data-testid={`badge-${badge}`}
      className={cn(
        "inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium",
        badge === "ai_observation" && "border-sky-300 bg-sky-50 text-sky-900",
        badge === "user_reported" && "border-violet-300 bg-violet-50 text-violet-900",
        badge === "uncertain" && "border-amber-300 bg-amber-50 text-amber-900",
      )}
    >
      {label(report, key, lang)}
    </span>
  );
}

/** Chips that open the source of each fact. Rule outputs are shown by the records they were worked out from. */
export function EvidenceChips({ ids, max = 3 }: { ids: string[]; max?: number }) {
  const { report, openEvidence } = useCaseReportCtx();
  const known = ids.filter((i) => report.evidence_map[i]);
  const direct = known.filter((i) => report.evidence_map[i].source !== "derived");
  const shown = (direct.length ? direct : known).slice(0, max);
  if (!shown.length) return null;
  return (
    <span className="mt-1 flex flex-wrap gap-1.5" data-testid="evidence-chips">
      {shown.map((id) => {
        const e = report.evidence_map[id];
        return (
          <button
            key={id}
            type="button"
            onClick={() => openEvidence(id)}
            aria-label={`Show the source: ${e.doc_label ?? e.kind}${e.page ? `, page ${e.page}` : ""}`}
            className="inline-flex min-h-8 items-center gap-1 rounded-full border bg-muted/40 px-2.5 py-1 text-xs text-ink hover:bg-muted"
          >
            <FileText aria-hidden className="size-3" />
            {e.doc_label ?? e.kind}
            {e.page ? ` · p.${e.page}` : ""}
          </button>
        );
      })}
    </span>
  );
}

/** The exact words a fact was read from, with the quote marked. The person's own file stays on their account. */
export function SourceDialog({ entityId, onClose }: { entityId: string | null; onClose: () => void }) {
  const { report, caseId } = useCaseReportCtx();
  const e = entityId ? report.evidence_map[entityId] : null;
  return (
    <Dialog open={!!e} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        {e && (
          <>
            <DialogHeader>
              <DialogTitle>
                {e.doc_label ?? e.kind}
                {e.page ? ` · page ${e.page}` : ""}
              </DialogTitle>
              <DialogDescription>{SOURCE_TEXT[e.source]}</DialogDescription>
            </DialogHeader>
            {e.quote ? (
              <blockquote className="rounded-md border-l-4 border-sky-600 bg-muted/40 p-3 text-sm">
                <mark className="bg-yellow-200 px-0.5 text-ink">{e.quote}</mark>
              </blockquote>
            ) : (
              <p className="text-sm text-muted-foreground">No exact words were kept for this item.</p>
            )}
            <p className="text-xs text-muted-foreground">
              How sure the reading is: {Math.round(e.confidence * 100)}%. {e.source === "ai_observed" && "An AI observation needs a clinician to confirm it."}
            </p>
            {e.doc_id && (
              <Link href={`/cases/${caseId}/documents`} className="text-sm font-medium text-primary underline-offset-4 hover:underline">
                Open your documents
              </Link>
            )}
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}

/** Small helper for the "Explain this" toggles. */
export function useToggle(initial = false): [boolean, () => void] {
  const [v, set] = useState(initial);
  return [v, () => set((x) => !x)];
}
