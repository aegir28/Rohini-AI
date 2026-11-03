"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";
import type { ReportItem } from "@/domain/types";
import { EvidenceChip } from "./evidence-chip";
import { t } from "@/i18n";

/**
 * The neutral case summary written for a second-opinion clinician: only what the records establish (the problem, the
 * timeline, the findings, the treatment and medicines documented so far, and what is missing). It is not a question and
 * is not numbered; the questions below it ask for the independent assessment.
 */
export function SecondOpinionBrief({ item }: { item: Pick<ReportItem, "text" | "evidenceIds"> }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(item.text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard unavailable */
    }
  };
  return (
    <aside aria-label={t("brief.aria")} data-testid="second-opinion-brief" className="space-y-2 rounded-2xl border bg-secondary/40 p-4">
      <div className="flex items-start justify-between gap-3">
        <h4 className="font-medium">{t("brief.title")}</h4>
        <button type="button" onClick={copy} aria-label={t("brief.copy")} data-no-print className="no-print text-muted-foreground hover:text-foreground">
          {copied ? <Check aria-hidden className="size-4" /> : <Copy aria-hidden className="size-4" />}
        </button>
      </div>
      <p className="text-sm leading-relaxed">{item.text}</p>
      <p className="text-xs text-muted-foreground">{t("brief.note")}</p>
      <div className="flex flex-wrap gap-1.5">
        {item.evidenceIds.slice(0, 4).map((id) => <EvidenceChip key={id} itemId={id} describes={item.text} />)}
      </div>
    </aside>
  );
}
