"use client";

import { PageIntro } from "@/components/layout/page-intro";
import { QuestionsPanel } from "@/components/case/questions-panel";
import { useCaseId } from "@/lib/case-routes";
import { t } from "@/i18n";

export default function QuestionsPage() {
  const caseId = useCaseId();
  return (
    <>
      <PageIntro title={t("questions.title")}>{t("questions.intro")}</PageIntro>
      <QuestionsPanel caseId={caseId} />
    </>
  );
}
