"use client";

import { motion } from "framer-motion";
import type { ConditionItem, MedicineCard, SymptomItem, TestGroup } from "@/domain/case-report";
import { pick, untranslated } from "@/domain/case-report";
import { RecordRequestList, recordRequestLines } from "@/components/shared/record-request-list";
import { cn } from "@/lib/utils";
import { useDashboard } from "./filter";
import { ui } from "./ui-text";

/**
 * The simple view: only results and outcomes, in plain words, in the order of the case type. Every piece is a section
 * of the one `case_report.v3` document; a section with nothing useful to say is not shown. Nothing technical appears
 * here (no ids, no specialist names, no counts without a meaning): that all sits behind "Show how Rohini AI checked this".
 */
const DOT: Record<string, string> = { green: "bg-ok", amber: "bg-watch", red: "bg-alert", grey: "bg-faint", ok: "bg-ok", watch: "bg-watch", alert: "bg-alert" };
const H2 = "font-heading text-2xl font-medium text-ink";

export function SimpleView() {
  const { report } = useDashboard();
  const order = report.default_sections.length ? report.default_sections : ["in_short", "symptoms", "possible_conditions", "prescription", "test_cards", "next_steps", "questions", "urgent"];
  return (
    <div className="space-y-7 text-base" data-testid="simple-view">
      {order.map((s) => {
        switch (s) {
          case "in_short":
            return <InShort key={s} />;
          case "symptoms":
            return <Symptoms key={s} />;
          case "possible_conditions":
            return <PossibleConditions key={s} />;
          case "prescription":
            return <PrescriptionShort key={s} />;
          case "test_cards":
            return <TestsShort key={s} />;
          case "urgent":
            return <TeamFindings key={s} which="default" />; // after the results, before the urgent note the dashboard places
          default:
            return null; // next steps, questions and the urgent note are placed by the dashboard itself
        }
      })}
    </div>
  );
}

/** Verified findings of the review team: the ones that change what to understand, do or ask are in the simple view. */
export function TeamFindings({ which }: { which: "default" | "details" }) {
  const { report, lang } = useDashboard();
  const items = report.team_findings[which];
  if (!items.length) return null;
  return (
    <Section id={`team-${which}`} title={ui(lang, "teamNoted")}>
      <ul className="surface space-y-3 p-4 text-base leading-snug sm:p-6" data-testid={`team-${which}`}>
        {items.map((l, i) => (
          <li key={i} className="flex gap-3">
            <span aria-hidden className="mt-2.5 size-2 shrink-0 rounded-full bg-primary" />
            <span>
              {pick(l.text, lang)}
              {l.specialist ? <span className="text-sm text-muted-foreground"> ({l.specialist})</span> : null}
            </span>
          </li>
        ))}
      </ul>
    </Section>
  );
}

function Section({ id, title, children }: { id: string; title: string; children: React.ReactNode }) {
  return (
    <section aria-labelledby={id} className="space-y-3" data-testid={`section-${id}`}>
      <h2 id={id} className={H2}>{title}</h2>
      {children}
    </section>
  );
}

function InShort() {
  const { report, lang } = useDashboard();
  if (!report.in_short.length) return null;
  return (
    <Section id="in-short" title={ui(lang, "inShort")}>
      <ul className="surface space-y-3 p-4 text-base leading-snug sm:p-6" data-testid="in-short">
        {report.in_short.map((l, i) => (
          <li key={i} className="flex gap-3">
            <span aria-hidden className="mt-2.5 size-2 shrink-0 rounded-full bg-primary" />
            <span>{pick(l.text, lang)}</span>
          </li>
        ))}
      </ul>
    </Section>
  );
}

function Symptoms() {
  const { report, lang } = useDashboard();
  if (!report.symptoms.length) return null;
  const groups = report.symptom_groups.length ? report.symptom_groups : [{ id: "other", title: { en: "Symptoms", simple: "Symptoms", hi: "लक्षण", hinglish: "Lakshan" } }];
  return (
    <Section id="symptoms" title={ui(lang, "yourSymptoms")}>
      <div className="surface divide-y divide-border" data-testid="symptoms">
        {groups.map((g) => {
          const items = report.symptoms.filter((s: SymptomItem) => s.group === g.id || (groups.length === 1 && g.id === "other"));
          if (!items.length) return null;
          return (
            <div key={g.id} className="p-3 sm:p-4">
              <h3 className="text-sm font-medium text-muted-foreground">{pick(g.title, lang)}</h3>
              <ul className="mt-2 space-y-1.5">
                {items.map((s, i) => (
                  <li key={i} className="text-base leading-snug">
                    {pick(s.text, lang)}
                    <span className="ml-2 text-base text-muted-foreground">({ui(lang, s.from === "you" ? "fromYou" : "fromRecords")})</span>
                  </li>
                ))}
              </ul>
            </div>
          );
        })}
      </div>
    </Section>
  );
}

function PossibleConditions() {
  const { report, lang } = useDashboard();
  if (!report.conditions.length && !report.red_flags.length) return null;
  return (
    <Section id="conditions" title={ui(lang, "doctorsConsider")}>
      {report.red_flags.length > 0 && (
        <ul role="alert" className="space-y-2" data-testid="red-flags">
          {report.red_flags.map((f, i) => (
            <li key={i} className="surface border-l-[3px] border-l-alert p-4">
              <span className="font-medium">{pick(f.text, lang)}</span>
              <span className="block text-sm">{pick(f.action, lang)}</span>
            </li>
          ))}
        </ul>
      )}
      <ol className="space-y-3" data-testid="conditions">
        {report.conditions.map((c: ConditionItem) => (
          <li key={c.rank} className="surface space-y-1.5 p-3 sm:p-4">
            <p className="text-xl font-medium text-ink">{pick(c.text, lang)}</p>
            <p><span className="font-medium">{ui(lang, "whyFits")}: </span>{pick(c.why, lang)}</p>
            {c.confirm && <p className="text-muted-foreground"><span className="font-medium">{ui(lang, "toConfirm")}: </span>{pick(c.confirm, lang)}</p>}
          </li>
        ))}
      </ol>
      <p className="text-sm font-medium" data-testid="conditions-note">{report.conditions_note ? pick(report.conditions_note, lang) : ui(lang, "notDiagnosis")}</p>
    </Section>
  );
}

export function PrescriptionDetails() {
  const { report, lang } = useDashboard();
  const rx = report.prescription;
  if (!rx && !report.prescription_cards.length) return null;
  return (
    <Section id="prescription-details" title={ui(lang, "prescriptionDetails")}>
      {rx?.doctor_wrote && (
        <div className="surface space-y-1 p-3 sm:p-4" data-testid="doctor-wrote">
          <p className="text-lg">{pick(rx.doctor_wrote.text, lang)}</p>
          {rx.doctor_wrote.fit_line && <p className="text-muted-foreground">{pick(rx.doctor_wrote.fit_line, lang)}</p>}
        </div>
      )}
      {rx && rx.vitals.length > 0 && (
        <div className="surface p-3 sm:p-4" data-testid="vitals">
          <p className="text-sm font-medium text-muted-foreground">{ui(lang, "vitals")}</p>
          <ul className="mt-2 flex flex-wrap gap-x-6 gap-y-2">
            {rx.vitals.map((v, i) => (
              <li key={i} className="flex items-center gap-2">
                <span aria-hidden className={cn("size-2.5 rounded-full", DOT[v.level])} />
                <span>{v.name}: {v.value}{v.word ? ` — ${pick(v.word, lang)}` : ""}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      <ul className="space-y-3" data-testid="medicine-cards">
        {report.prescription_cards.map((m: MedicineCard, i) => (
          <motion.li key={i} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04, duration: 0.4 }} className="surface space-y-1.5 p-3 sm:p-4">
            <p className="text-xl font-medium text-ink">{m.name}{m.dose ? ` ${m.dose}` : ""}</p>
            <p>{pick(m.purpose, lang)}</p>
            {m.how && <p><span className="font-medium">{pick(m.how, lang)}</span></p>}
            {m.ends && (
              <p className="flex items-center gap-2 text-muted-foreground">
                <span aria-hidden className={cn("size-2.5 rounded-full", m.finished ? "bg-faint" : "bg-ok")} />
                {pick(m.ends, lang)}
              </p>
            )}
            {m.side_effects && <p className="text-muted-foreground"><span className="font-medium">{ui(lang, "watchFor")}: </span>{pick(m.side_effects, lang)}</p>}
            {untranslated(m.purpose, lang) && <p className="text-sm text-faint">English</p>}
          </motion.li>
        ))}
      </ul>
      {rx?.advice.map((a, i) => (
        <p key={i} className="px-1">{pick(a.text, lang)}</p>
      ))}
      {rx?.follow_up && (
        <p className="flex items-center gap-2 px-1" data-testid="follow-up">
          <span aria-hidden className={cn("size-2.5 rounded-full", rx.follow_up.passed ? "bg-watch" : "bg-ok")} />
          {pick(rx.follow_up.text, lang)}
        </p>
      )}
    </Section>
  );
}

function Glance({ normal, attention }: { normal: string[]; attention: string[] }) {
  const { lang } = useDashboard();
  const total = normal.length + attention.length;
  if (!total) return null;
  return (
    <div className="surface space-y-2 p-3 sm:p-4" data-testid="tests-glance">
      <p className="text-sm font-medium text-muted-foreground">{ui(lang, "glance")}</p>
      <div className="flex h-3 overflow-hidden rounded-full bg-card-raised" role="img" aria-label={`${normal.length} ${ui(lang, "normalWord")}, ${attention.length} ${ui(lang, "needsAttention")}`}>
        <div className="bg-ok" style={{ width: `${(normal.length / total) * 100}%` }} />
        <div className="bg-alert" style={{ width: `${(attention.length / total) * 100}%` }} />
      </div>
      <p>
        <span className="font-medium">{ui(lang, "normalWord")}</span> ({normal.length}): {normal.join(", ") || "-"}
      </p>
      {attention.length > 0 && (
        <p>
          <span className="font-medium">{ui(lang, "needsAttention")}</span> ({attention.length}): {attention.join(", ")}
        </p>
      )}
    </div>
  );
}

export function TestsDetails() {
  const { report, lang } = useDashboard();
  if (!report.test_cards.length) return null;
  return (
    <Section id="tests-details" title={ui(lang, "allTests")}>
      {report.tests_glance && <Glance {...report.tests_glance} />}
      <div className="space-y-3" data-testid="test-cards">
        {report.test_cards.map((g: TestGroup) => (
          <div key={g.group} className="surface space-y-3 p-3 sm:p-4">
            <div>
              <h3 className="text-xl font-medium text-ink">{pick(g.title, lang)}</h3>
              <p className="text-muted-foreground">{pick(g.summary, lang)}</p>
            </div>
            <ul className="divide-y divide-border">
              {g.tests.map((t, i) => {
                const head = (
                  <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <span className="flex items-center gap-2 font-medium">
                      <span aria-hidden className={cn("size-3 rounded-full", DOT[t.colour])} />
                      {pick(t.status_word, lang)}
                    </span>
                    <span className="text-lg text-ink">{t.name}</span>
                    <span className="text-muted-foreground">{t.value}{t.range ? ` (${t.range})` : ""}</span>
                  </span>
                );
                const body = (
                  <>
                    {t.measures && <p className="text-muted-foreground">{pick(t.measures, lang)}</p>}
                    <p>{pick(t.meaning, lang)}</p>
                    {t.trend && <p className="text-muted-foreground">{pick(t.trend.text, lang)}</p>}
                  </>
                );
                const fine = t.colour === "green";
                return fine ? (
                  <li key={i} className="py-2.5 first:pt-0 last:pb-0">
                    <details>
                      <summary className="cursor-pointer">{head}</summary>
                      <div className="mt-1 space-y-1">{body}</div>
                    </details>
                  </li>
                ) : (
                  <li key={i} className="space-y-1 py-3 first:pt-0 last:pb-0">
                    <p>{head}</p>
                    {body}
                  </li>
                );
              })}
            </ul>
            {g.together && <p className="surface bg-card-raised p-3">{pick(g.together, lang)}</p>}
          </div>
        ))}
      </div>
    </Section>
  );
}

/** What to do next: plain numbered steps (who to see first and what to ask about). */
export function NextStepsSimple() {
  const { report, lang } = useDashboard();
  const steps = report.next_steps_short.length ? report.next_steps_short : report.next_steps.slice(0, 3);
  if (!steps.length) return null;
  return (
    <Section id="next" title={ui(lang, "whatToDo")}>
      <ol className="space-y-2" data-testid="next-steps">
        {steps.map((st, i) => (
          <li key={i} className="surface flex items-start gap-3 p-3">
            <span aria-hidden className="tabular grid size-7 shrink-0 place-items-center rounded-full bg-accent text-sm font-medium text-primary">{i + 1}</span>
            <span className="text-base leading-snug">{pick(st.text, lang)}</span>
          </li>
        ))}
      </ol>
    </Section>
  );
}

/** Records worth collecting before the next visit: a missing scan image, a missing prescription, a test result not
 * yet in the records. Never a diagnosis and never a treatment suggestion, only what to bring. */
export function MissingRecords() {
  const { report, lang } = useDashboard();
  if (!report.record_requests.length) return null;
  return (
    <Section id="missing-records" title={ui(lang, "recordsToCollect")}>
      <RecordRequestList
        intro={ui(lang, "recordsIntro")}
        lines={recordRequestLines(report.record_requests.map((r) => ({ text: pick(r.text, lang), kind: r.kind })))}
        copyLabel={ui(lang, "copy")}
        copiedLabel={ui(lang, "copied")}
        shareLabel={ui(lang, "shareList")}
      />
    </Section>
  );
}

export function UrgentHelp() {
  const { report, lang } = useDashboard();
  return (
    <Section id="urgent-help" title={ui(lang, "urgentHelp")}>
      <p className="surface border-l-[3px] border-l-alert p-3 sm:p-4" data-testid="urgent-help">{pick(report.seek_help, lang)}</p>
    </Section>
  );
}

/** Your prescription: one line per medicine ("Name dose: what it is for; how to take it; until when"), the course status once. */
function PrescriptionShort() {
  const { report, lang } = useDashboard();
  if (!report.rx_lines.length && !report.notes.length) return null;
  const fu = report.prescription?.follow_up;
  return (
    <Section id="prescription" title={ui(lang, "yourPrescription")}>
      {report.rx_status && <p className="font-medium" data-testid="rx-status">{pick(report.rx_status, lang)}</p>}
      <ul className="surface divide-y divide-border" data-testid="rx-lines">
        {report.rx_lines.map((l, i) => (
          <li key={i} className="p-3 text-base leading-snug">{pick(l.text, lang)}</li>
        ))}
      </ul>
      {report.notes.map((n, i) => (
        <p key={i} role="note" className="surface border-l-[3px] border-l-info bg-card-raised p-4">{pick(n.text, lang)}</p>
      ))}
      {fu && (
        <p className="flex items-center gap-2 px-1" data-testid="follow-up">
          <span aria-hidden className={cn("size-2.5 rounded-full", fu.passed ? "bg-watch" : "bg-ok")} />
          {pick(fu.text, lang)}
        </p>
      )}
    </Section>
  );
}

/** Your test reports: only what needs attention, one line each with a simple example, then one line for the rest. */
function TestsShort() {
  const { report, lang } = useDashboard();
  const t = report.tests_short;
  if (!t.attention.length && !t.normal_line && !t.other_reports.length) return null;
  return (
    <Section id="tests" title={ui(lang, "yourTests")}>
      <ul className="surface divide-y divide-border" data-testid="tests-short">
        {t.attention.map((l, i) => (
          <li key={i} className="flex items-start gap-3 p-4 text-base leading-snug">
            <span aria-hidden className={cn("mt-2 size-3 shrink-0 rounded-full", DOT[l.colour ?? "amber"])} />
            <span>{pick(l.text, lang)}</span>
          </li>
        ))}
        {t.normal_line && <li className="p-4 text-base leading-snug">{pick(t.normal_line, lang)}</li>}
        {t.other_reports.map((l, i) => (
          <li key={`r${i}`} className="p-4 text-base leading-snug">{pick(l.text, lang)}</li>
        ))}
      </ul>
    </Section>
  );
}
