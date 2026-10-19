"use client";

import { useState } from "react";
import { useQuery } from "@/lib/use-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { PageIntro } from "@/components/layout/page-intro";
import { AdminNav } from "@/components/layout/admin-nav";
import { useIsAdmin } from "@/features/case/hooks";
import type { RegistryName, SampleRating } from "@/lib/api/types";

const TABS: { id: RegistryName; label: string }[] = [
  { id: "medicines", label: "Medicines" },
  { id: "lab_ranges", label: "Lab ranges" },
  { id: "red_flags", label: "Warning signs" },
  { id: "case_types", label: "Case-type rules" },
  { id: "specialist_packs", label: "Specialist packs" },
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
  if (!on) return <p className="py-10 text-sm text-muted-foreground">This page is not available.</p>;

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
      setMessage("Could not save. Please try again.");
    }
  };
  const rate = async (runId: string, rating: SampleRating) => {
    try {
      await api.rateAdminSample({ runId, rating, comment: comment[runId] });
      setMessage("Rating saved.");
      queue.reload();
    } catch {
      setMessage("Could not save. Please try again.");
    }
  };

  return (
    <div className="space-y-10" data-testid="admin-clinical-review">
      <AdminNav current="/admin/clinical-review" />
      <PageIntro title="Clinical review">
        Approve the facts Agent Jenny uses, one item at a time. Items that are not approved are still used, with cautious wording, and are flagged here.
      </PageIntro>
      {message && <p role="status" className="text-sm">{message}</p>}

      <section className="space-y-3">
        <div role="tablist" className="flex flex-wrap gap-2">
          {TABS.map((t) => (
            <button key={t.id} role="tab" aria-selected={tab === t.id} onClick={() => setTab(t.id)} className={`rounded-full border px-3 py-1 text-sm ${tab === t.id ? "bg-primary text-primary-foreground" : ""}`}>
              {t.label} ({counts(t.id)} approved)
            </button>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Search" aria-label="Search" className="rounded-xl border bg-background p-2" />
          <label><input type="checkbox" checked={onlyDraft} onChange={(e) => setOnlyDraft(e.target.checked)} /> Only items waiting for approval</label>
        </div>
        <ul className="space-y-2 text-sm">
          {items.slice(0, 60).map((i) => (
            <li key={i.key} className="rounded-xl border p-3">
              <p className="font-medium">{i.name} <span className="text-xs font-normal text-muted-foreground">{i.group} · {i.status}</span></p>
              <p>{i.text}</p>
              {i.watch && <p className="text-muted-foreground">Watch for: {i.watch}</p>}
              <div className="mt-2 flex gap-2">
                {i.status === "draft" ? (
                  <Button onClick={() => review(i.key, "approved")}>Approve</Button>
                ) : (
                  <Button variant="outline" onClick={() => review(i.key, "draft")}>Back to draft</Button>
                )}
              </div>
            </li>
          ))}
          {items.length === 0 && <li className="text-muted-foreground">Nothing to show.</li>}
          {items.length > 60 && <li className="text-muted-foreground">Showing 60 of {items.length}. Search to narrow it down.</li>}
        </ul>
      </section>

      <section className="space-y-3">
        <h2 className="text-base font-medium">Rate a sample report</h2>
        <p className="text-sm text-muted-foreground">Random synthetic reports. A rating of &quot;minor&quot; or &quot;major error&quot; becomes a regression case.</p>
        <ul className="space-y-3 text-sm">
          {(queue.data ?? []).map((q) => (
            <li key={q.run_id} className="rounded-xl border p-3">
              <p className="font-medium">{q.title ?? "Report"}</p>
              <ul className="list-disc pl-5">{q.in_short.map((l, n) => <li key={n}>{l}</li>)}</ul>
              <textarea value={comment[q.run_id] ?? ""} onChange={(e) => setComment({ ...comment, [q.run_id]: e.target.value })} rows={2} placeholder="Comment (optional)" aria-label="Comment" className="mt-2 w-full rounded-xl border bg-background p-2" />
              <div className="mt-2 flex flex-wrap gap-2">
                <Button onClick={() => rate(q.run_id, "correct")}>Correct</Button>
                <Button variant="outline" onClick={() => rate(q.run_id, "minor_error")}>Minor error</Button>
                <Button variant="outline" onClick={() => rate(q.run_id, "major_error")}>Major error</Button>
              </div>
            </li>
          ))}
          {(queue.data ?? []).length === 0 && <li className="text-muted-foreground">No report is waiting.</li>}
        </ul>
      </section>
    </div>
  );
}
