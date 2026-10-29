"use client";

import { Suspense } from "react";
import { CaseFrame } from "@/components/case/case-frame";
import { LoadingState } from "@/components/medical/states";
import { TraceProvider } from "@/features/trace/trace-context";
import { useCaseId } from "@/lib/case-routes";

export function CaseLayoutClient({ children }: { children: React.ReactNode }) {
  const caseId = useCaseId();
  // In the phone app the id is read from the address after the page loads; nothing is asked of the server before it is known.
  if (!caseId) return <LoadingState rows={2} />;
  return (
    // useSearchParams (deep-linked evidence) needs a Suspense boundary.
    <Suspense fallback={<LoadingState rows={2} />}>
      <TraceProvider caseId={caseId}>
        <CaseFrame caseId={caseId}>{children}</CaseFrame>
      </TraceProvider>
    </Suspense>
  );
}
