import { CircleHelp, FileSearch, FileText, Siren, Sparkles, Split, type LucideIcon } from "lucide-react";
import type { Lang } from "@/domain/case-report";
import { ta } from "@/i18n/app-text";
import { FINDING_LABELS, type FindingLabel } from "@/lib/app/ui-logic";
import { cn } from "@/lib/utils";

/** Colour is never the only signal: every label is an icon, a word, and (for a gap) a dashed edge. */
const STYLE: Record<FindingLabel, { icon: LucideIcon; cls: string }> = {
  fact: { icon: FileText, cls: "border-fact/30 bg-fact-soft text-fact" },
  interpretation: { icon: Sparkles, cls: "border-interp/30 bg-interp-soft text-interp" },
  uncertain: { icon: CircleHelp, cls: "border-uncertain/40 bg-uncertain-soft text-uncertain" },
  missing: { icon: FileSearch, cls: "border-dashed border-missing/60 bg-missing-soft text-missing" },
  differ: { icon: Split, cls: "border-disagree/40 bg-disagree-soft text-disagree" },
  urgent: { icon: Siren, cls: "border-urgent/50 bg-urgent-soft text-urgent" },
};

export function FindingLabelPill({ label, lang, className }: { label: FindingLabel; lang: Lang; className?: string }) {
  const { icon: Icon, cls } = STYLE[label];
  return (
    <span
      data-label={label}
      title={ta(`label.${label}.long`, {}, lang)}
      className={cn("inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-sm font-medium", cls, className)}
    >
      <Icon aria-hidden className="size-4" />
      {ta(`label.${label}`, {}, lang)}
    </span>
  );
}

/** "What do these labels mean?": the six labels with their one-line meaning, closed until asked for. */
export function LabelLegend({ lang }: { lang: Lang }) {
  return (
    <details className="rounded-xl border bg-card px-4 py-1 text-sm" data-testid="label-legend">
      <summary className="flex min-h-12 cursor-pointer items-center text-muted-foreground">
        {FINDING_LABELS.map((l) => ta(`label.${l}`, {}, lang)).join(" · ")}
      </summary>
      <ul className="space-y-3 pb-3 pt-1">
        {FINDING_LABELS.map((l) => (
          <li key={l} className="space-y-1">
            <FindingLabelPill label={l} lang={lang} />
            <p className="text-muted-foreground">{ta(`label.${l}.long`, {}, lang)}</p>
          </li>
        ))}
      </ul>
    </details>
  );
}
