"use client";

import type { CaseReport, Text4 } from "@/domain/case-report";
import { pick, trStr } from "@/domain/case-report";
import type { AdminFullAnalysis } from "@/lib/api/types";
import { ui } from "@/components/dashboard/ui-text";

/**
 * The report as a clean, printable document: the simple view (symptoms, what doctors usually consider, prescription,
 * tests, next steps, the 5 + 5 questions, warning signs, disclaimer), in the case's language and always on the light
 * theme, with the case name, the report version and the date. The browser's "Save as PDF" makes the file from this page.
 */
export function PrintableReport({
  report,
  caseName,
  version,
  generatedOn,
  full,
}: {
  report: CaseReport;
  caseName: string;
  version: number | null;
  generatedOn: string;
  full?: AdminFullAnalysis | null;
}) {
  const lang = report.lang;
  const t = (x: Text4) => pick(x, lang);
  const rx = report.prescription;
  return (
    <article className="print-light mx-auto max-w-3xl space-y-6 bg-background p-6 text-base text-foreground" data-testid="printable-report">
      <header className="space-y-1 border-b pb-4">
        <p className="font-heading text-2xl font-semibold text-primary">SevoAI</p>
        <h1 className="font-heading text-3xl font-medium text-ink">{caseName}</h1>
        <p className="text-sm text-muted-foreground">
          {version ? `Report v${version} · ` : ""}
          {generatedOn}
          {report.synthetic ? ` · ${report.banner}` : ""}
        </p>
      </header>

      {report.in_short.length > 0 && (
        <Block title={ui(lang, "inShort")}>
          <ul className="list-disc space-y-1 pl-5">{report.in_short.map((l, i) => <li key={i}>{t(l.text)}</li>)}</ul>
        </Block>
      )}
      {report.symptoms.length > 0 && (
        <Block title={ui(lang, "yourSymptoms")}>
          {report.symptom_groups.map((g) => (
            <div key={g.id}>
              <h3 className="text-sm font-medium text-muted-foreground">{t(g.title)}</h3>
              <ul className="list-disc pl-5">{report.symptoms.filter((s) => s.group === g.id).map((s, i) => <li key={i}>{t(s.text)}</li>)}</ul>
            </div>
          ))}
        </Block>
      )}
      {report.conditions.length > 0 && (
        <Block title={ui(lang, "doctorsConsider")}>
          <ol className="list-decimal space-y-2 pl-5">
            {report.conditions.map((c) => (
              <li key={c.rank}>
                <strong>{t(c.text)}</strong>
                <div>{ui(lang, "whyFits")}: {t(c.why)}</div>
                {c.confirm && <div>{ui(lang, "toConfirm")}: {t(c.confirm)}</div>}
              </li>
            ))}
          </ol>
          <p className="font-medium">{report.conditions_note ? t(report.conditions_note) : ui(lang, "notDiagnosis")}</p>
        </Block>
      )}
      {(rx || report.prescription_cards.length > 0) && (
        <Block title={ui(lang, "yourPrescription")}>
          {rx?.doctor_wrote && <p>{t(rx.doctor_wrote.text)}{rx.doctor_wrote.fit_line ? ` ${t(rx.doctor_wrote.fit_line)}` : ""}</p>}
          {rx && rx.vitals.length > 0 && <p>{ui(lang, "vitals")}: {rx.vitals.map((v) => `${v.name} ${v.value}${v.word ? ` (${t(v.word)})` : ""}`).join("; ")}</p>}
          {report.prescription_cards.map((m, i) => (
            <div key={i} className="break-inside-avoid rounded-xl border p-3">
              <strong>{m.name}{m.dose ? ` ${m.dose}` : ""}</strong>
              <div>{t(m.purpose)}</div>
              {m.how && <div>{t(m.how)}</div>}
              {m.ends && <div>{t(m.ends)}</div>}
              {m.side_effects && <div className="text-sm">{ui(lang, "watchFor")}: {t(m.side_effects)}</div>}
            </div>
          ))}
          {rx?.follow_up && <p>{t(rx.follow_up.text)}</p>}
        </Block>
      )}
      {report.test_cards.length > 0 && (
        <Block title={ui(lang, "yourTests")}>
          {report.test_cards.map((g) => (
            <div key={g.group} className="break-inside-avoid space-y-1">
              <h3 className="font-medium">{t(g.title)}</h3>
              <ul className="space-y-2">
                {g.tests.map((x, i) => (
                  <li key={i}>
                    <strong>{t(x.status_word)}</strong> · {x.name}: {x.value}{x.range ? ` (${x.range})` : ""}
                    {x.measures && <div className="text-sm">{t(x.measures)}</div>}
                    <div className="text-sm">{t(x.meaning)}</div>
                    {x.trend && <div className="text-sm">{t(x.trend.text)}</div>}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </Block>
      )}
      {report.next_steps.length > 0 && (
        <Block title={ui(lang, "whatToDo")}>
          <ol className="list-decimal space-y-1 pl-5">{report.next_steps.map((s, i) => <li key={i}>{t(s.text)}</li>)}</ol>
        </Block>
      )}
      <Block title={ui(lang, "questions")}>
        {(["current", "second"] as const).map((k) => (
          <div key={k} className="break-inside-avoid">
            <h3 className="font-medium">{ui(lang, k)}</h3>
            {k === "second" && <p className="italic">{trStr(report.questions.second_opener, report.questions.second_opener_i18n, lang)}</p>}
            <ol className="list-decimal space-y-1 pl-5">
              {report.questions[k].map((q) => <li key={q.id}>{trStr(q.text, q.i18n, lang)}</li>)}
            </ol>
          </div>
        ))}
      </Block>
      <Block title={ui(lang, "urgentHelp")}>
        <p>{t(report.seek_help)}</p>
      </Block>
      <footer className="border-t pt-3 text-sm text-muted-foreground">{t(report.disclaimer)}</footer>

      {full && <FullAnalysis report={report} full={full} />}
    </article>
  );
}

function Block({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-2">
      <h2 className="font-heading text-xl font-medium text-ink">{title}</h2>
      {children}
    </section>
  );
}

type Payload = Record<string, unknown>;
const asArr = (v: unknown): Payload[] => (Array.isArray(v) ? (v as Payload[]) : []);

/** Administrators only: the internal review pages (specialist findings, consistency checks, the final checker's log). */
function FullAnalysis({ report, full }: { report: CaseReport; full: AdminFullAnalysis }) {
  const specialists = full.artifacts.filter((a) => a.kind === "specialist");
  const quality = full.artifacts.find((a) => a.kind === "quality_log");
  const changed = full.artifacts.find((a) => a.kind === "what_changed");
  return (
    <section className="space-y-4 border-t-2 pt-6" data-testid="full-analysis">
      <h2 className="font-heading text-2xl font-medium text-ink">Full analysis (internal, administrators only)</h2>
      <Block title="Consistency checks">
        <ul className="list-disc pl-5 text-sm">
          {[...report.alerts, ...report.gaps].map((a, i) => <li key={i}>{a.text.en}</li>)}
          {!report.alerts.length && !report.gaps.length && <li>None.</li>}
        </ul>
        <p className="text-sm">Safety guard: {report.guard.status}; removed {JSON.stringify(report.guard.removed)}; fixed {report.guard.fixed.join(", ") || "none"}.</p>
      </Block>
      <Block title="Final quality checker log">
        <pre className="whitespace-pre-wrap text-xs">{JSON.stringify(quality?.payload ?? {}, null, 2)}</pre>
      </Block>
      {changed && <Block title="What changed"><pre className="whitespace-pre-wrap text-xs">{JSON.stringify(changed.payload, null, 2)}</pre></Block>}
      <Block title={`Specialist findings (${specialists.length})`}>
        <ul className="space-y-2 text-sm">
          {specialists.map((s) => {
            const rep = (s.payload.report ?? {}) as Payload;
            return (
              <li key={s.key} className="break-inside-avoid">
                <strong>{String(rep.name ?? s.key)}</strong> · {String(s.payload.status ?? s.status)}
                {s.payload.reason_code ? ` (${String(s.payload.reason_code)})` : ""}
                <ul className="list-disc pl-5">
                  {asArr(rep.findings).slice(0, 6).map((f, i) => <li key={i}>{String(f.text ?? "")}</li>)}
                </ul>
              </li>
            );
          })}
        </ul>
      </Block>
    </section>
  );
}
