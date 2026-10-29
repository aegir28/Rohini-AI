"use client";

import { FileSearch } from "lucide-react";
import { EmptyState, ErrorState, LoadingState } from "@/components/medical/states";
import { useCase } from "@/features/case/hooks";
import type { QueryResult } from "@/lib/use-query";
import { caseHref } from "@/lib/case-routes";

/**
 * Wraps every results screen: loading, error and "not ready yet" are handled
 * once, consistently. A `null` result means the analysis hasn't produced data.
 */
export function ResultsGate<T>({
  query,
  caseId,
  children,
}: {
  query: QueryResult<T | null>;
  caseId: string;
  children: (data: T) => React.ReactNode;
}) {
  // What the person can actually do next depends on where the case is, so the empty state says that, not a generic
  // "see progress" (there is no progress to see before any reports were added).
  const { data: c } = useCase(caseId);
  if (query.status === "loading") return <LoadingState rows={3} />;
  if (query.status === "error") return <ErrorState onRetry={query.reload} />;
  if (!query.data) {
    const notStarted = c?.status === "draft" || c?.status === "awaiting_upload";
    if (notStarted) {
      return (
        <EmptyState
          icon={FileSearch}
          title="Your review hasn’t started"
          body="Add your reports first. This page fills in once we’ve reviewed them."
          action={{ label: "Add your reports", href: caseHref(caseId, "/upload") }}
        />
      );
    }
    return (
      <EmptyState
        icon={FileSearch}
        title={c?.status === "processing" ? "Still being prepared" : "This isn’t ready yet"}
        body="This fills in once we’ve reviewed your reports. You can see where things stand on the Analysis page."
        action={{ label: "See progress", href: caseHref(caseId, "/analysis") }}
      />
    );
  }
  return <>{children(query.data)}</>;
}
