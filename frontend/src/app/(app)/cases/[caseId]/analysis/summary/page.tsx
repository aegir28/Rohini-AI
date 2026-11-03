"use client";

import { ResultsGate } from "@/components/case/results-gate";
import { BackLink } from "@/components/layout/back-link";
import { PageIntro } from "@/components/layout/page-intro";
import { EvidenceChip } from "@/components/medical/evidence-chip";
import { FlagMarker, KindTag, flagSurface } from "@/components/medical/markers";
import { useSynthesis } from "@/features/case/hooks";
import type { SynthesisItem } from "@/domain/types";
import { cn } from "@/lib/utils";
import { caseHref } from "@/lib/case-routes";
import { useCaseId } from "@/lib/case-routes";
import { t } from "@/i18n";

const groups = (): { title: string; groups: SynthesisItem["group"][] }[] => [
  { title: t("sum.g1"), groups: ["fact", "proposal"] },
  { title: t("diff.agree"), groups: ["agreement"] },
  { title: t("sum.g3"), groups: ["disagreement"] },
  { title: t("sum.g4"), groups: ["missing"] },
  { title: t("sum.g5"), groups: ["uncertainty"] },
  { title: t("sum.g6"), groups: ["medication"] },
  { title: t("sum.g7"), groups: ["interpretation"] },
  { title: t("sum.g8"), groups: ["clarification"] },
];

const impactRank = { high: 0, medium: 1, low: 2 } as const;

function Item({ item }: { item: SynthesisItem }) {
  return (
    <li className={cn("space-y-1.5", item.flag && cn("rounded-2xl border p-4", flagSurface[item.flag]))}>
      <p className="text-[1.05rem] leading-relaxed">{item.text}</p>
      <div className="flex flex-wrap items-center gap-2">
        <KindTag kind={item.kind} plain />
        {item.flag && <FlagMarker flag={item.flag} />}
        <EvidenceChip itemId={item.id} describes={item.text} />
      </div>
    </li>
  );
}

export default function SummaryPage() {
  const caseId = useCaseId();
  const q = useSynthesis(caseId);
  return (
    <>
      <BackLink href={caseHref(caseId, "/analysis")}>{t("tab.analysis")}</BackLink>
      <PageIntro title={t("sum.title")}>
        {t("sum.intro")}
      </PageIntro>
      <ResultsGate query={q} caseId={caseId}>
        {(s) => (
          <div className="space-y-12">
            <p className="text-sm text-muted-foreground">
              {t("sum.preparedBy")} <strong className="font-medium text-foreground">{t("sum.notDoctor")}</strong> {t("sum.noDecisions")}
            </p>

            {groups().map((g) => {
              const items = s.items
                .filter((i) => g.groups.includes(i.group))
                .sort((a, b) => impactRank[a.impact ?? "low"] - impactRank[b.impact ?? "low"]);
              if (!items.length) return null;
              return (
                <section key={g.title} aria-label={g.title} className="space-y-5">
                  <h3 className="text-2xl">{g.title}</h3>
                  <ul className="space-y-5">{items.map((i) => <Item key={i.id} item={i} />)}</ul>
                </section>
              );
            })}

            <details className="text-sm">
              <summary className="cursor-pointer text-muted-foreground hover:text-foreground">{t("sum.weighs")}</summary>
              <div className="mt-4 space-y-3 text-muted-foreground">
                <p>
                  {t("sum.rubric")}
                  {s.reviewer.escalated && ` ${s.reviewer.escalationReason ?? ""}`}
                </p>
                <ul className="space-y-1">
                  {s.rubric.map((r) => <li key={r.factor}>{r.factor} — <span className="text-foreground">{r.weight}</span></li>)}
                </ul>
              </div>
            </details>
          </div>
        )}
      </ResultsGate>
    </>
  );
}
