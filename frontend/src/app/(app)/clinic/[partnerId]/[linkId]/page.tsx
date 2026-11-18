"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { CircleAlert } from "lucide-react";
import { Dashboard } from "@/components/dashboard/dashboard";
import { Skeleton } from "@/components/medical/states";
import { useUiLang } from "@/features/family/language";
import { tcl } from "@/i18n/clinic-text";
import { api } from "@/lib/api";
import { useQuery } from "@/lib/use-query";

/** One case a patient sent to the clinic: the same report the patient sees, opened by a member of the clinic. */
export default function ClinicCasePage() {
  const { partnerId, linkId } = useParams<{ partnerId: string; linkId: string }>();
  const lang = useUiLang();
  const report = useQuery(`clinic-case:${partnerId}:${linkId}`, () => api.openClinicInboxCase(partnerId, linkId).catch(() => null));

  return (
    <div className="space-y-4">
      <Link href="/clinic" className="text-sm font-medium text-primary hover:underline">
        {tcl("clinic.back", {}, lang)}
      </Link>
      {report.status === "loading" && report.data === undefined && (
        <div className="space-y-4" role="status" aria-busy="true">
          <Skeleton className="h-8 w-2/3" />
          <Skeleton className="h-32 w-full" />
        </div>
      )}
      {report.data === null && (
        <div className="surface flex items-center gap-3 border-destructive/30 p-5" role="alert">
          <CircleAlert aria-hidden className="size-6 shrink-0 text-destructive" />
          <p>{tcl("clinic.caseGone", {}, lang)}</p>
        </div>
      )}
      {report.data && <Dashboard report={report.data.caseReport} caseId="clinic-case" viewerName="Doctor" />}
    </div>
  );
}
