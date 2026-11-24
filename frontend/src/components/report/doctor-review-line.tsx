"use client";

import { useEffect, useState } from "react";
import type { FactReview } from "@/domain/case-facts";
import { api } from "@/lib/api";
import { t } from "@/i18n";

function humanDate(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric" }).format(d);
}

/**
 * Confirmed Case File v0, for the patient: one plain line on their own case ("Your doctor reviewed these facts on <date>:
 * N confirmed, M corrected") and, for each corrected fact, what the report said beside what the doctor typed. The report's
 * own text is never changed. Renders nothing when there is no review or the feature is off (the server answers 404).
 */
export function DoctorReviewLine({ caseId }: { caseId: string }) {
  const [review, setReview] = useState<FactReview | null>(null);

  useEffect(() => {
    let live = true;
    void (async () => {
      try {
        const r = await api.getCaseFactReview(caseId);
        if (live) setReview(r);
      } catch {
        if (live) setReview(null);
      }
    })();
    return () => {
      live = false;
    };
  }, [caseId]);

  if (!review) return null;
  const vars = { date: humanDate(review.reviewedAt), confirmed: review.confirmed, corrected: review.corrected, notSure: review.notSure };
  return (
    <section className="no-print space-y-2 border-t pt-6" aria-labelledby="doctor-review-heading" data-testid="doctor-review">
      <h2 id="doctor-review-heading" className="font-heading text-lg text-ink">{t("cfile.patient.title")}</h2>
      <p>{review.notSure > 0 ? t("cfile.patient.lineNotSure", vars) : t("cfile.patient.line", vars)}</p>
      {review.correctedFacts.length > 0 && (
        <ul className="space-y-2">
          {review.correctedFacts.map((f) => (
            <li key={f.key} className="surface p-3 text-sm">
              <p className="text-muted-foreground">{t("cfile.patient.reportSaid", { text: f.label })}</p>
              <p className="font-medium">{t("cfile.patient.correctedBy", { text: f.correction })}</p>
            </li>
          ))}
        </ul>
      )}
      <p className="text-xs text-muted-foreground">{t("cfile.patient.unchanged")}</p>
    </section>
  );
}
