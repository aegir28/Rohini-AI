"use client";

import { useReportVersions, useWhatChanged } from "@/features/case/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

/** Report v1, v2, v3 ... (newest by default) with a short "What changed" list for the one on screen. */
export function VersionBar({ caseId, selected, onSelect }: { caseId: string; selected: string | null; onSelect: (runId: string | null) => void }) {
  const versions = useReportVersions(caseId).data ?? [];
  const newest = versions.length ? versions[versions.length - 1] : undefined;
  const current = versions.find((v) => v.runId === selected) ?? newest;
  const changed = useWhatChanged(current && current.version > 1 ? current.runId : undefined).data;
  if (versions.length < 2) return null;
  return (
    <div className="no-print space-y-3 rounded-2xl border p-4" data-testid="version-bar">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className="text-muted-foreground">{t("vb.version")}</span>
        {versions.map((v) => (
          <button
            key={v.runId}
            type="button"
            aria-pressed={current?.runId === v.runId}
            onClick={() => onSelect(v.runId === newest?.runId ? null : v.runId)}
            className={cn("rounded-full border px-3 py-1", current?.runId === v.runId && "bg-primary text-primary-foreground")}
          >
            v{v.version}
          </button>
        ))}
      </div>
      {changed && changed.length > 0 && (
        <div>
          <p className="text-sm font-medium">{t("print.changed")}</p>
          <ul className="mt-1 list-disc pl-5 text-sm">
            {changed.map((line, i) => <li key={i}>{line}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}
