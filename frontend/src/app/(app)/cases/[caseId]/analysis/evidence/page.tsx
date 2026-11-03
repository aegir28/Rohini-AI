"use client";

import { ChevronDown } from "lucide-react";
import { ResultsGate } from "@/components/case/results-gate";
import { BackLink } from "@/components/layout/back-link";
import { PageIntro } from "@/components/layout/page-intro";
import { ClaimRow } from "@/components/medical/claim-row";
import { useEvidence } from "@/features/case/hooks";
import type { VerificationStatus } from "@/domain/types";
import { caseHref } from "@/lib/case-routes";
import { useCaseId } from "@/lib/case-routes";
import { t } from "@/i18n";

const groups = (): { title: string; hint: string; statuses: VerificationStatus[]; open?: boolean }[] => [
  { title: t("ev.confirmed"), hint: t("ev.confirmedHint"), statuses: ["supported"], open: true },
  { title: t("ev.partly"), hint: t("ev.partlyHint"), statuses: ["partially_supported"] },
  { title: t("ev.notConfirmed"), hint: t("ev.notConfirmedHint"), statuses: ["unclear", "contradicted", "insufficient_evidence"], open: true },
];

export default function EvidencePage() {
  const caseId = useCaseId();
  const q = useEvidence(caseId);
  return (
    <>
      <BackLink href={caseHref(caseId, "/analysis")}>{t("tab.analysis")}</BackLink>
      <PageIntro title={t("ev.title")}>
        {t("ev.intro")}
      </PageIntro>
      <ResultsGate query={q} caseId={caseId}>
        {(data) => {
          const title = (id: string) => data.sources.find((s) => s.id === id)?.title ?? id;
          const removed = data.claims.filter((c) => c.removed).length;
          return (
            <div className="space-y-10">
              <p className="text-lg">
                {t("ev.weChecked")} {data.claims.length} {t("ev.statements")}
                {removed > 0 && (removed === 1 ? t("ev.removedOne") : t("ev.removedMany", { n: removed }))}
              </p>

              <div className="divide-y border-y">
                {groups().map((g) => {
                  const claims = data.claims.filter((c) => g.statuses.includes(c.status));
                  if (!claims.length) return null;
                  return (
                    <details key={g.title} className="group py-1" open={g.open}>
                      <summary className="flex cursor-pointer list-none items-center gap-4 py-4">
                        <div className="min-w-0 flex-1">
                          <h3 className="text-xl">{g.title} <span className="text-muted-foreground">· {claims.length}</span></h3>
                          <p className="text-muted-foreground">{g.hint}</p>
                        </div>
                        <ChevronDown aria-hidden className="size-5 shrink-0 text-muted-foreground transition-transform group-open:rotate-180" />
                      </summary>
                      <ul className="space-y-6 pb-6">
                        {claims.map((c) => <ClaimRow key={c.id} claim={c} sourceTitle={title} />)}
                      </ul>
                    </details>
                  );
                })}
              </div>

              <details className="text-sm">
                <summary className="cursor-pointer text-muted-foreground hover:text-foreground">{t("ev.library")}</summary>
                <ul className="mt-4 space-y-3 text-muted-foreground">
                  {data.sources.map((s) => (
                    <li key={s.id}>
                      <p className="font-medium text-foreground">{s.title}</p>
                      <p>{s.publisher} · {s.year} · {s.licence}</p>
                    </li>
                  ))}
                </ul>
              </details>
            </div>
          );
        }}
      </ResultsGate>
    </>
  );
}
