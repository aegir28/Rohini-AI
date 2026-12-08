"use client";

import { useState } from "react";
import { useQuery } from "@/lib/use-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { PageIntro } from "@/components/layout/page-intro";
import { AdminNav } from "@/components/layout/admin-nav";
import { useIsAdmin } from "@/features/case/hooks";
import type { RegistryName, SampleRating } from "@/lib/api/types";
import { t } from "@/i18n";
import { ts } from "@/i18n/staff";

const tabs = (): { id: RegistryName; label: string }[] => [
  { id: "medicines", label: t("acr.medicines") },
  { id: "lab_ranges", label: t("acr.labs") },
  { id: "red_flags", label: t("acr.warning") },
  { id: "case_types", label: t("acr.rules") },
  { id: "specialist_packs", label: ts("acr.packs") },
  { id: "must_not_miss", label: t("acr.mustNotMiss") },
];

/** Administrators only: a doctor approves registry items one by one, and rates sample reports. */
export default function ClinicalReviewPage() {
  const admin = useIsAdmin();
  const on = admin.data === true;
  const registries = useQuery("admin-registries", () => api.listAdminRegistries(), { enabled: on });
  const queue = useQuery("admin-sample-queue", () => api.getAdminSampleQueue(5), { enabled: on });
  const [tab, setTab] = useState<RegistryName>("medicines");
  const [filter, setFilter] = useState("");
  const [onlyDraft, setOnlyDraft] = useState(true);
  const [comment, setComment] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<string | null>(null);

  if (admin.status === "loading") return null;
  if (!on) return <p className="py-10 text-sm text-muted-foreground">{t("admin.unavailable")}</p>;

  const items = (registries.data?.[tab] ?? []).filter(
    (i) => (!onlyDraft || i.status === "draft") && (filter === "" || `${i.key} ${i.name} ${i.text}`.toLowerCase().includes(filter.toLowerCase())),
  );
  const counts = (name: RegistryName) => {
    const all = registries.data?.[name] ?? [];
    return `${all.filter((i) => i.status === "approved").length}/${all.length}`;
  };

  const review = async (item: string, status: "draft" | "approved") => {
    try {
      await api.reviewAdminRegistryItem(tab, item, status);
      setMessage(`${item}: ${status}`);
      registries.reload();
    } catch {
      setMessage(t("rerr.failed"));
    }
  };
  const rate = async (runId: string, rating: SampleRating) => {
    try {
      await api.rateAdminSample({ runId, rating, comment: comment[runId] });
      setMessage(t("acr.saved"));
      queue.reload();
    } catch {
      setMessage(t("rerr.failed"));
    }
  };

  return (
    <div className="space-y-10" data-testid="admin-clinical-review">
      <AdminNav current="/admin/clinical-review" />
      <PageIntro title={t("admin.clinicalReview")}>
        {t("acr.intro")}
      </PageIntro>
      {message && <p role="status" className="text-sm">{message}</p>}

      <section className="space-y-3">
        <div role="tablist" className="flex flex-wrap gap-2">
          {tabs().map((tab_) => (
            <button key={tab_.id} role="tab" aria-selected={tab === tab_.id} onClick={() => setTab(tab_.id)} className={`rounded-full border px-3 py-1 text-sm ${tab === tab_.id ? "bg-primary text-primary-foreground" : ""}`}>
              {tab_.label} ({counts(tab_.id)} {t("acr.approvedParen")}
            </button>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder={t("acr.search")} aria-label={t("acr.search")} className="rounded-xl border bg-background p-2" />
          <label><input type="checkbox" checked={onlyDraft} onChange={(e) => setOnlyDraft(e.target.checked)} /> {t("acr.onlyWaiting")}</label>
        </div>
        <ul className="space-y-2 text-sm">
          {items.slice(0, 60).map((i) => (
            <li key={i.key} className="rounded-xl border p-3">
              <p className="font-medium">{i.name} <span className="text-xs font-normal text-muted-foreground">{i.group} · {i.status}</span></p>
              <p>{i.text}</p>
              {i.watch && <p className="text-muted-foreground">{t("acr.watch")} {i.watch}</p>}
              <div className="mt-2 flex gap-2">
                {i.status === "draft" ? (
                  <Button onClick={() => review(i.key, "approved")}>{t("acr.approve")}</Button>
                ) : (
                  <Button variant="outline" onClick={() => review(i.key, "draft")}>{t("acr.draft")}</Button>
                )}
              </div>
            </li>
          ))}
          {items.length === 0 && <li className="text-muted-foreground">{t("acr.nothing")}</li>}
          {items.length > 60 && <li className="text-muted-foreground">{t("acr.showing", { n: items.length })}</li>}
        </ul>
      </section>

      <section className="space-y-3">
        <h2 className="text-base font-medium">{t("acr.rate")}</h2>
        <p className="text-sm text-muted-foreground">{"Random synthetic reports. A rating of \"minor\" or \"major error\" becomes a regression case."}</p>
        <ul className="space-y-3 text-sm">
          {(queue.data ?? []).map((q) => (
            <li key={q.run_id} className="rounded-xl border p-3">
              <p className="font-medium">{q.title ?? "Report"}</p>
              <ul className="list-disc pl-5">{q.in_short.map((l, n) => <li key={n}>{l}</li>)}</ul>
              <textarea value={comment[q.run_id] ?? ""} onChange={(e) => setComment({ ...comment, [q.run_id]: e.target.value })} rows={2} placeholder={t("acr.comment")} aria-label={t("acr.commentAria")} className="mt-2 w-full rounded-xl border bg-background p-2" />
              <div className="mt-2 flex flex-wrap gap-2">
                <Button onClick={() => rate(q.run_id, "correct")}>{t("acr.correct")}</Button>
                <Button variant="outline" onClick={() => rate(q.run_id, "minor_error")}>{t("acr.minor")}</Button>
                <Button variant="outline" onClick={() => rate(q.run_id, "major_error")}>{t("acr.major")}</Button>
              </div>
            </li>
          ))}
          {(queue.data ?? []).length === 0 && <li className="text-muted-foreground">{t("acr.noReport")}</li>}
        </ul>
      </section>
    </div>
  );
}
