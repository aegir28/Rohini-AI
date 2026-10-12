"use client";

import { Dashboard } from "@/components/dashboard/dashboard";
import { useAuth } from "@/features/auth/auth-context";
import { useRunCaseReport } from "@/features/case/hooks";

/**
 * While a review is still running, the part of the dashboard that needs only the case (the four cards, the short
 * points, the charts and the questions) is shown as soon as the server has it, under the animation. The animation
 * stays until the review is finished; the finished report then replaces this one. A report the safety check blocked is
 * never shown early.
 */
export function ProgressiveReport({ runId, caseId }: { runId: string | undefined; caseId: string }) {
  const { user } = useAuth();
  const preview = useRunCaseReport(runId, true);
  const report = preview.data && !preview.data.blocked ? preview.data : null;
  if (!report) return null;
  return (
    <div className="mt-8" data-testid="progressive-report">
      <Dashboard report={report} caseId={caseId} viewerName={user?.displayName || user?.email || undefined} />
    </div>
  );
}
