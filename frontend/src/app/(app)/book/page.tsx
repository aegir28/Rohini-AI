"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/layout/page-header";
import { BookFlow } from "@/components/visit/book-flow";
import { FlagGate } from "@/components/visit/flag-gate";
import { useUiLang } from "@/features/family/language";
import { tvp } from "@/i18n/visit-patient-text";

function Body() {
  const lang = useUiLang();
  const params = useSearchParams();
  // From a finished result: the case and its run ride along so the doctor can be sent the one-page brief (if the patient agrees).
  const caseId = params.get("case") || undefined;
  const runId = params.get("run") || undefined;
  // "Change time" on a booking: /book?reschedule=<booking id> (the same clinic, one step).
  const reschedule = params.get("reschedule") || undefined;
  return (
    <>
      <PageHeader title={tvp("book.title", {}, lang)} className="sr-only" />
      <BookFlow caseId={caseId} runId={runId} rescheduleId={reschedule} />
    </>
  );
}

/** /book[?case=..&run=..]: the patient's booking flow on Visit Flow v2. Behind NEXT_PUBLIC_VISIT_FLOW_ENABLED. */
export default function BookPage() {
  return (
    <FlagGate>
      <Suspense fallback={null}>
        <Body />
      </Suspense>
    </FlagGate>
  );
}
