"use client";

import { useState } from "react";
import { useQuery } from "@/lib/use-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { PageIntro } from "@/components/layout/page-intro";
import { AdminNav } from "@/components/layout/admin-nav";
import { useIsAdmin } from "@/features/case/hooks";
import { t } from "@/i18n";

const DAYS = 30;

/** Administrators only: how often each kind of mistake happened over time, the reports sent in, and a batch re-analyse. */
export default function AdminErrorsPage() {
  const admin = useIsAdmin();
  const stats = useQuery("admin-error-stats", () => api.getAdminErrorStats(DAYS), { enabled: admin.data === true });
  const reports = useQuery("admin-error-reports", () => api.listAdminErrorReports(), { enabled: admin.data === true });
  const [ids, setIds] = useState("");
  const [mode, setMode] = useState<"quick" | "full">("quick");
  const [result, setResult] = useState<string | null>(null);

  if (admin.status === "loading") return null;
  if (admin.data !== true) return <p className="py-10 text-sm text-muted-foreground">{t("admin.unavailable")}</p>;

  const rows = new Map<string, { corrected: number; reported: number }>();
  for (const r of stats.data?.auto_corrected ?? []) {
    const e = rows.get(r.code) ?? { corrected: 0, reported: 0 };
    e.corrected += r.count;
    rows.set(r.code, e);
  }
  for (const r of stats.data?.reported ?? []) {
    const e = rows.get(r.code) ?? { corrected: 0, reported: 0 };
    e.reported += r.count;
    rows.set(r.code, e);
  }
  const perDay = new Map<string, number>();
  for (const r of [...(stats.data?.auto_corrected ?? []), ...(stats.data?.reported ?? [])]) perDay.set(r.day, (perDay.get(r.day) ?? 0) + r.count);
  const days = [...perDay.entries()].sort(([a], [b]) => a.localeCompare(b));
  const peak = Math.max(1, ...days.map(([, n]) => n));

  const reanalyse = async () => {
    const list = ids.split(/[\s,]+/).filter(Boolean);
    if (!list.length) return;
    try {
      const out = await api.adminReanalyze(list, mode);
      setResult(t("aerr.started", { n: Object.keys(out).length, m: list.length }));
    } catch {
      setResult(t("aerr.startFailed"));
    }
  };

  return (
    <div className="space-y-10" data-testid="admin-errors">
      <AdminNav current="/admin/errors" />
      <PageIntro title={t("aerr.title")}>{t("aerr.mistakesLast")} {DAYS} {t("aerr.daysSuffix")}</PageIntro>
      <section>
        <h2 className="mb-2 text-base font-medium">{t("aerr.byKind")}</h2>
        <table className="w-full text-sm">
          <thead><tr className="text-left text-muted-foreground"><th>{t("aerr.kind")}</th><th>{t("aerr.fixed")}</th><th>{t("aerr.reported")}</th></tr></thead>
          <tbody>
            {[...rows.entries()].map(([code, v]) => (
              <tr key={code} className="border-t"><td className="py-1.5">{code}</td><td>{v.corrected}</td><td>{v.reported}</td></tr>
            ))}
            {rows.size === 0 && <tr><td colSpan={3} className="py-3 text-muted-foreground">{t("aerr.nothing")}</td></tr>}
          </tbody>
        </table>
      </section>
      <section>
        <h2 className="mb-2 text-base font-medium">{t("aerr.overTime")}</h2>
        <div className="flex h-24 items-end gap-1" aria-label={t("aerr.perDay")}>
          {days.map(([day, n]) => (
            <div key={day} title={`${day}: ${n}`} className="w-3 rounded-t bg-primary" style={{ height: `${(n / peak) * 100}%` }} />
          ))}
        </div>
      </section>
      <section>
        <h2 className="mb-2 text-base font-medium">{t("aerr.recent")}</h2>
        <ul className="space-y-2 text-sm">
          {(reports.data ?? []).map((r) => (
            <li key={r.id} className="rounded-xl border p-3">
              <p>{r.mistake}</p>
              <p className="text-xs text-muted-foreground">{r.created_at.slice(0, 10)} · {r.section ?? "—"} · {r.status}{r.draft_case ? ` · ${r.draft_case}` : ""}</p>
            </li>
          ))}
        </ul>
      </section>
      <section className="space-y-2">
        <h2 className="text-base font-medium">{t("aerr.reanalyseMany")}</h2>
        <textarea value={ids} onChange={(e) => setIds(e.target.value)} rows={3} placeholder={t("aerr.ids")} className="w-full rounded-xl border bg-background p-2 text-sm" />
        <div className="flex items-center gap-3 text-sm">
          <label><input type="radio" checked={mode === "quick"} onChange={() => setMode("quick")} /> {t("aerr.quick")}</label>
          <label><input type="radio" checked={mode === "full"} onChange={() => setMode("full")} /> {t("aerr.full")}</label>
          <Button onClick={reanalyse}>{t("reanalyse.go")}</Button>
        </div>
        {result && <p role="status" className="text-sm">{result}</p>}
      </section>
    </div>
  );
}
