"use client";

import Link from "next/link";
import { FolderOpen } from "lucide-react";
import { DocumentList } from "@/components/case/documents";
import { EvidenceReview } from "@/components/case/evidence-review";
import { PageIntro } from "@/components/layout/page-intro";
import { EmptyState, ErrorState, LoadingState, PartialNotice } from "@/components/medical/states";
import { useDocuments } from "@/features/case/hooks";
import { caseHref } from "@/lib/case-routes";
import { useCaseId } from "@/lib/case-routes";
import { t } from "@/i18n";

export default function DocumentsPage() {
  const caseId = useCaseId();
  const docs = useDocuments(caseId);

  if (docs.status === "loading") return <LoadingState rows={2} />;
  if (docs.status === "error") return <ErrorState onRetry={docs.reload} />;
  const documents = docs.data ?? [];
  const attention = documents.filter((d) => d.status === "needs_attention" || d.status === "failed");
  const partial = documents.filter((d) => d.status === "partially_read");

  return (
    <>
      <PageIntro title={t("docs.title")}>{t("docs.intro")}</PageIntro>
      {attention.length > 0 && (
        <div className="mb-6">
          <PartialNotice title={`${attention.length} ${attention.length === 1 ? "report needs" : "reports need"} a clearer copy`}>
            {t("docs.someUnclear")}
          </PartialNotice>
        </div>
      )}
      {partial.length > 0 && (
        <div className="mb-6">
          <PartialNotice title={`${partial.length} ${partial.length === 1 ? "report was" : "reports were"} only partly read`}>
            {t("docs.partRead")}
          </PartialNotice>
        </div>
      )}
      {documents.length === 0 ? (
        <EmptyState icon={FolderOpen} title={t("docs.emptyTitle")} body={t("docs.emptyBody")} action={{ label: t("docs.add"), href: caseHref(caseId, "/upload") }} />
      ) : (
        <DocumentList documents={documents} />
      )}
      {documents.some((d) => d.type === "prescription") && (
        <div className="mt-8">
          <EvidenceReview caseId={caseId} />
        </div>
      )}
      <p className="mt-6 text-sm">
        <Link href={caseHref(caseId)} className="text-primary underline underline-offset-4">{t("docs.backOverview")}</Link>
      </p>
    </>
  );
}
