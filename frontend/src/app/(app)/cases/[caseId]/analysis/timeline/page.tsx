"use client";

import { ResultsGate } from "@/components/case/results-gate";
import { BackLink } from "@/components/layout/back-link";
import { PageIntro } from "@/components/layout/page-intro";
import { TimelineChecks, TimelineView } from "@/components/medical/timeline-view";
import { useTimeline } from "@/features/case/hooks";
import { caseHref } from "@/lib/case-routes";
import { useCaseId } from "@/lib/case-routes";
import { t } from "@/i18n";

export default function TimelinePage() {
  const caseId = useCaseId();
  const timeline = useTimeline(caseId);
  return (
    <>
      <BackLink href={caseHref(caseId, "/analysis")}>{t("tab.analysis")}</BackLink>
      <PageIntro title={t("an.timeline")}>{t("tl.intro")}</PageIntro>
      <ResultsGate query={timeline} caseId={caseId}>
        {(data) => (
          <div className="space-y-10">
            <TimelineView data={data} />
            <TimelineChecks checks={data.checks} />
          </div>
        )}
      </ResultsGate>
    </>
  );
}
