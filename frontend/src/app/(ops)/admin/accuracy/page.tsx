"use client";

import { useQuery } from "@/lib/use-query";
import { api } from "@/lib/api";
import { PageIntro } from "@/components/layout/page-intro";
import { AdminNav } from "@/components/layout/admin-nav";
import { useIsAdmin } from "@/features/case/hooks";
import type { AccuracyField, AdminAccuracyRun } from "@/lib/api/types";
import { t } from "@/i18n";
import { ts } from "@/i18n/staff";

const DAYS = 90;
const pct = (x: number | null | undefined) => (x === null || x === undefined ? "–" : `${(x * 100).toFixed(2)} %`);

/** Administrators only: accuracy and coverage per field and per kind of case, over time, with the doctors' ratings. */
export default function AdminAccuracyPage() {
  const admin = useIsAdmin();
  const data = useQuery("admin-accuracy", () => api.getAdminAccuracy(DAYS), { enabled: admin.data === true });

  if (admin.status === "loading") return null;
  if (admin.data !== true) return <p className="py-10 text-sm text-muted-foreground">{t("admin.unavailable")}</p>;

  const runs: AdminAccuracyRun[] = data.data?.runs ?? [];
  const latest = runs[runs.length - 1];
  const fields: [string, AccuracyField][] = Object.entries(latest?.scores.overall?.fields ?? {});
  const types = Object.entries(latest?.scores.by_case_type ?? {});
  const ratings = data.data?.ratings ?? [];
  const total = (r: string) => ratings.filter((x) => x.rating === r).reduce((n, x) => n + x.count, 0);
  const rated = total("correct") + total("minor_error") + total("major_error");

  return (
    <div className="space-y-10" data-testid="admin-accuracy">
      <AdminNav current="/admin/accuracy" />
      <PageIntro title={t("admin.accuracy")}>
        {"Scores on the synthetic gold set, run by the release gate. They measure Rohini AI's own pipeline, not medical accuracy."}
      </PageIntro>

      {!latest ? (
        <p className="text-sm text-muted-foreground">{t("aacc.noRun")} <code>accuracy_report.py --publish</code>.</p>
      ) : (
        <>
          <section className="grid gap-3 sm:grid-cols-5" aria-label={t("aacc.latest")}>
            <Stat label={t("admin.accuracy")} value={pct(latest.scores.overall?.accuracy)} />
            <Stat label={t("aacc.completeness")} value={pct(latest.scores.overall?.completeness ?? latest.scores.overall?.coverage)} />
            <Stat label={t("aacc.contradictions")} value={String(latest.scores.overall?.contradictions ?? 0)} />
            <Stat label={t("aacc.hallucinations")} value={String(latest.scores.hallucinations?.length ?? 0)} />
            <Stat label={t("aacc.gate")} value={latest.passed ? "Passed" : "Failed"} />
          </section>
          <section>
            <h2 className="mb-2 text-base font-medium">{t("aacc.byField")}</h2>
            <table className="w-full text-sm">
              <thead><tr className="text-left text-muted-foreground"><th>{t("aacc.field")}</th><th>{t("aacc.shown")}</th><th>{t("admin.accuracy")}</th><th>{t("aacc.inDocs")}</th><th>{t("aacc.coverage")}</th></tr></thead>
              <tbody>
                {fields.map(([name, v]) => (
                  <tr key={name} className="border-t"><td className="py-1.5">{name}</td><td>{v.shown}</td><td>{pct(v.accuracy)}</td><td>{v.present}</td><td>{pct(v.coverage)}</td></tr>
                ))}
              </tbody>
            </table>
          </section>
          <section>
            <h2 className="mb-2 text-base font-medium">{t("aacc.byCase")}</h2>
            <table className="w-full text-sm">
              <thead><tr className="text-left text-muted-foreground"><th>{t("aerr.kind")}</th><th>{t("nav.cases")}</th><th>{t("admin.accuracy")}</th><th>{t("aacc.completeness")}</th></tr></thead>
              <tbody>
                {types.map(([name, v]) => (
                  <tr key={name} className="border-t"><td className="py-1.5">{name}</td><td>{v.cases}</td><td>{pct(v.accuracy)}</td><td>{pct(v.completeness ?? v.coverage)}</td></tr>
                ))}
              </tbody>
            </table>
          </section>
          {latest.scores.specialists && (
            <section data-testid="specialist-accuracy">
              <h2 className="mb-2 text-base font-medium">{ts("aacc.specialists")}</h2>
              <p className="mb-2 text-sm text-muted-foreground">
                {ts("aacc.specLine", { recall: pct(latest.scores.specialists.recall), precision: pct(latest.scores.specialists.precision), cases: latest.scores.specialists.cases, min: pct(latest.scores.specialists.min_precision) })}
              </p>
              {latest.scores.specialists.flagged.length === 0 ? (
                <p className="text-sm">{ts("aacc.noneFlagged")}</p>
              ) : (
                <ul className="grid gap-x-6 text-sm sm:grid-cols-2">
                  {latest.scores.specialists.flagged.map((s) => (
                    <li key={s}>{t("aacc.flaggedLine", { name: s.replaceAll("_", " "), p: pct(latest.scores.specialists?.specialties[s]?.precision), r: pct(latest.scores.specialists?.specialties[s]?.recall) })}</li>
                  ))}
                </ul>
              )}
            </section>
          )}
          <section>
            <h2 className="mb-2 text-base font-medium">{t("aerr.overTime")}</h2>
            <div className="flex h-24 items-end gap-1" aria-label={t("aacc.perRun")}>
              {runs.map((r) => {
                const a = r.scores.overall?.accuracy ?? 0;
                return <div key={r.created_at} title={`${r.created_at.slice(0, 10)} ${r.git_sha}: ${pct(a)}`} className="w-3 rounded-t bg-primary" style={{ height: `${Math.max(2, (a - 0.9) * 1000)}%` }} />;
              })}
            </div>
            <p className="mt-1 text-xs text-muted-foreground">{t("aacc.bars")}</p>
          </section>
          {(latest.scores.top_errors?.length ?? 0) > 0 && (
            <section>
              <h2 className="mb-2 text-base font-medium">{t("aacc.topErrors")}</h2>
              <ul className="text-sm">{latest.scores.top_errors?.map(([code, n]) => <li key={code}>{code}: {n}</li>)}</ul>
            </section>
          )}
        </>
      )}

      <section>
        <h2 className="mb-2 text-base font-medium">{t("aacc.ratings")}</h2>
        {rated === 0 ? (
          <p className="text-sm text-muted-foreground">{t("aacc.noRated")}</p>
        ) : (
          <p className="text-sm">{t("aacc.ratedLine", { n: rated, c: total("correct"), mi: total("minor_error"), ma: total("major_error") })}</p>
        )}
      </section>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border p-3">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="text-lg font-medium">{value}</p>
    </div>
  );
}
