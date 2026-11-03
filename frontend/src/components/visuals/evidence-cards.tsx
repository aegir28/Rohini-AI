import type { EvidenceCardModel } from "@/lib/visuals/evidence-cards";
import { EvidenceChip } from "@/components/medical/evidence-chip";
import { t, tr } from "@/i18n";

export function EvidenceCards({ cards }: { cards: EvidenceCardModel[] }) {
  if (!cards.length) return null;
  return (
    <ul className="grid gap-3 sm:grid-cols-2" data-testid="evidence-cards">
      {cards.map((c) => (
        <li key={c.id} className="space-y-2 rounded-xl border p-4 text-sm">
          <p className="font-medium">{tr(c.title)}</p>
          <p>{c.statement}</p>
          {c.quote && <blockquote className="border-l-2 pl-3 text-muted-foreground">“{c.quote}”</blockquote>}
          <p className="text-xs">
            {c.verification === "checked_against_page" ? t("ec.checked") : t("ec.uncertain")}
          </p>
          <div className="flex flex-wrap gap-2">
            {c.evidenceIds.map((id) => <EvidenceChip key={id} itemId={id} describes={c.statement} />)}
          </div>
        </li>
      ))}
    </ul>
  );
}
