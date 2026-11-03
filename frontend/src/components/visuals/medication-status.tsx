import { EvidenceChip } from "@/components/medical/evidence-chip";
import type { MedicationModel } from "@/lib/visuals/medication";
import { t, tr } from "@/i18n";

/** What the records say about each medicine and its review status; or, with no prescription, a plain statement. */
export function MedicationStatus({ model }: { model: MedicationModel }) {
  return (
    <div className="space-y-3" data-testid="medication-status">
      {model.rows.length > 0 ? (
        <ul className="space-y-2">
          {model.rows.map((m) => (
            <li key={m.id} className="rounded-xl border bg-card p-3 text-sm">
              <p className="font-medium">{m.name}</p>
              <dl className="mt-1 grid gap-x-6 gap-y-0.5 sm:grid-cols-2">
                <div><dt className="inline text-muted-foreground">{t("med.strength")} </dt><dd className="inline">{m.dose ?? "not written"}</dd></div>
                <div><dt className="inline text-muted-foreground">{t("med.directions")} </dt><dd className="inline">{m.directions ?? "not written"}</dd></div>
                <div><dt className="inline text-muted-foreground">{t("med.howLong")} </dt><dd className="inline">{m.duration ?? "not written"}</dd></div>
                <div><dt className="inline text-muted-foreground">{t("med.purpose")} </dt><dd className="inline">{m.purposeDocumented ? m.purpose : "not written in the records"}</dd></div>
              </dl>
              <p className={m.concern ? "mt-1 font-medium text-watch" : "mt-1"}>
                <span className="text-muted-foreground">{t("med.review")} </span>
                {tr(m.review)}
              </p>
              {m.missing && <p className="text-muted-foreground">{t("med.missing")} {m.missing}</p>}
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {m.evidenceIds.slice(0, 2).map((id) => <EvidenceChip key={id} itemId={id} describes={m.name} />)}
              </div>
            </li>
          ))}
        </ul>
      ) : null}
      {model.notice && (
        <div role="note" className="rounded-xl border border-watch/50 bg-uncertain-soft p-3 text-sm text-foreground">
          <p>{model.notice.text}</p>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {model.notice.evidenceIds.slice(0, 2).map((id) => <EvidenceChip key={id} itemId={id} describes={model.notice?.text} />)}
          </div>
        </div>
      )}
      <p className="text-xs text-muted-foreground">{t("med.note")}</p>
    </div>
  );
}
