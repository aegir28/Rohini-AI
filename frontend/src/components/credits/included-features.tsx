"use client";

import { Check } from "lucide-react";
import type { Lang } from "@/domain/case-report";
import { tcr } from "@/i18n/credits-text";

/**
 * The same for every plan, so it is shown once under the cards. Every line is something the app really does today:
 *  - languages: the report is written in English, Hindi or Hinglish (domain/case-report.ts LANGS);
 *  - upload: PDF and photo files, and prescriptions, lab reports and imaging reports are recognised (lib/upload-rules.ts,
 *    backend casemodel/classify.py);
 *  - summary, questions to ask the doctor, warning signs: sections of the report (CaseReport in_short, the 5 + 5 questions,
 *    red_flags);
 *  - PDF: the report page's "Download report (PDF)" opens the print view, which the browser saves as a PDF. Shown on the
 *    website only (it is not verified inside the phone app's web view);
 *  - refund: a run that ends failed gives its report back automatically (credits ledger, refund_run).
 * There is deliberately no line about patient profiles: the app's limit on them is one setting for every account, not a
 * plan feature (see docs/credits.md). Nothing here claims a diagnosis, a prescription or treatment advice.
 */
export function IncludedFeatures({ lang, web }: { lang: Lang; /** The website build: also lists the PDF download. */ web: boolean }) {
  const keys = ["languages", "upload", "summary", "questions", "warnings", ...(web ? ["pdf"] : []), "refund"] as const;
  return (
    <section aria-labelledby="plan-included-title" className="@container space-y-3 rounded-2xl border bg-card p-4" data-testid="plan-included">
      <h3 id="plan-included-title" className="font-heading text-base font-semibold">
        {tcr("plan.included.title", {}, lang)}
      </h3>
      <ul className="grid gap-x-6 gap-y-2 text-sm @xl:grid-cols-2">
        {keys.map((k) => (
          <li key={k} className="flex items-start gap-2">
            <Check aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />
            <span>{tcr(`plan.feature.${k}`, {}, lang)}</span>
          </li>
        ))}
      </ul>
      <p className="text-xs text-muted-foreground">{tcr("plan.prepNote", {}, lang)}</p>
    </section>
  );
}
