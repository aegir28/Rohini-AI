"use client";

import { useEffect, useMemo, useState } from "react";
import { AlertOctagon } from "lucide-react";
import type { CaseReport, Lang, ReadingLevel } from "@/domain/case-report";
import { pick, untranslated } from "@/domain/case-report";
import { cn } from "@/lib/utils";
import { CaseReportProvider, label, useCaseReportCtx as useCaseReportCtx } from "./context";
import { EvidenceChips, SourceDialog } from "./evidence";
import { ItemList, Line, QuestionList, Section } from "./sections";
import { Visuals } from "./viz";

const LANG_NAMES: Record<Lang, string> = { en: "English", hi: "हिन्दी", hinglish: "Hinglish" };
const PREF_KEY = "sevoai.casereport.prefs.v1";

function loadPrefs(): { lang: Lang; level: ReadingLevel } {
  try {
    const p = JSON.parse(window.localStorage.getItem(PREF_KEY) ?? "{}") as { lang?: Lang; level?: ReadingLevel };
    return { lang: p.lang && ["en", "hi", "hinglish"].includes(p.lang) ? p.lang : "en", level: p.level === "simple" ? "simple" : "detailed" };
  } catch {
    return { lang: "en", level: "detailed" };
  }
}

/**
 * The case report page body, generated from one `case_report.v3` document. The language and the reading level are
 * switches on that same document; nothing is fetched again.
 *
 * Protection is done in the page only, and is not a claim that a screenshot can be stopped: no file or export exists
 * anywhere in the contract, the report is hidden when printing, the page carries a light watermark with the viewer's
 * name and the case id, and the server sends `Cache-Control: no-store`.
 */
export function CaseReportView({ report, caseId, viewerName = "Demo viewer", imageUrls = {} }: { report: CaseReport; caseId: string; viewerName?: string; imageUrls?: Record<string, string> }) {
  const [lang, setLang] = useState<Lang>("en");
  const [level, setLevel] = useState<ReadingLevel>("detailed");
  const [tab, setTab] = useState<"report" | "doctor">("report");
  const [source, setSource] = useState<string | null>(null);

  useEffect(() => {
    const p = loadPrefs();
    setLang(p.lang);
    setLevel(p.level);
  }, []);
  useEffect(() => {
    try {
      window.localStorage.setItem(PREF_KEY, JSON.stringify({ lang, level }));
    } catch {
      /* a preference only */
    }
  }, [lang, level]);

  const ctx = useMemo(() => ({ report, caseId, lang, level, openEvidence: setSource, imageUrls }), [report, caseId, lang, level, imageUrls]);
  const L = (k: string) => label(report, k, lang);
  const watermark = `${viewerName} · ${caseId.slice(0, 8)}`;
  const blocked = report.guard.status === "blocked";

  if (blocked) {
    return (
      <p role="alert" className="rounded-md border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900" data-testid="case-report-blocked">
        This report was held back by a safety check and is not shown. Nothing in it was changed. Please try the analysis again.
      </p>
    );
  }

  return (
    <CaseReportProvider value={ctx}>
      <div className="case-report-root relative" data-testid="case-report">
        {/* Light watermark: the viewer's name and the case id, repeated. It is a deterrent, not a lock. */}
        <div aria-hidden className="pointer-events-none fixed inset-0 z-0 overflow-hidden select-none" data-testid="watermark">
          <div className="absolute -inset-1/2 grid rotate-[-24deg] grid-cols-4 gap-x-24 gap-y-28 text-xs text-foreground opacity-[0.045]">
            {Array.from({ length: 48 }, (_, i) => (
              <span key={i}>{watermark}</span>
            ))}
          </div>
        </div>

        <div className="relative z-10 space-y-8">
          <p role="note" className="rounded-md border border-amber-300 bg-amber-50 p-2 text-center text-xs text-amber-900">{report.banner}</p>

          {report.urgent.show && report.urgent.text && (
            <div role="alert" className="flex gap-3 rounded-xl border-2 border-red-700 bg-red-50 p-4 text-red-950" data-testid="urgent-banner">
              <AlertOctagon aria-hidden className="mt-0.5 size-6 shrink-0" />
              <div>
                <p className="font-semibold">{L("urgent")}</p>
                <p className="text-sm">{pick(report.urgent.text, lang, level)}</p>
              </div>
            </div>
          )}

          <div className="no-print flex flex-wrap items-center gap-x-6 gap-y-3" role="group" aria-label="Report display">
            <div role="tablist" aria-label="View" className="inline-flex rounded-lg border p-0.5">
              {(["report", "doctor"] as const).map((t) => (
                <button
                  key={t}
                  role="tab"
                  type="button"
                  aria-selected={tab === t}
                  onClick={() => setTab(t)}
                  className={cn("min-h-9 rounded-md px-3 text-sm font-medium", tab === t ? "bg-primary text-primary-foreground" : "hover:bg-muted")}
                >
                  {t === "report" ? "Report" : "Doctor view"}
                </button>
              ))}
            </div>
            <fieldset className="flex items-center gap-1" aria-label="Language">
              {(Object.keys(LANG_NAMES) as Lang[]).map((l) => (
                <button key={l} type="button" aria-pressed={lang === l} onClick={() => setLang(l)} className={cn("min-h-9 rounded-md border px-3 text-sm", lang === l ? "border-primary bg-primary/10 font-medium" : "hover:bg-muted")}>
                  {LANG_NAMES[l]}
                </button>
              ))}
            </fieldset>
            {lang === "en" && (
              <fieldset className="flex items-center gap-1" aria-label="Reading level">
                {(["detailed", "simple"] as const).map((v) => (
                  <button key={v} type="button" aria-pressed={level === v} onClick={() => setLevel(v)} className={cn("min-h-9 rounded-md border px-3 text-sm", level === v ? "border-primary bg-primary/10 font-medium" : "hover:bg-muted")}>
                    {v === "detailed" ? "Detailed" : "Simple (age 9-10)"}
                  </button>
                ))}
              </fieldset>
            )}
          </div>
          {lang !== "en" && (
            <p className="text-xs text-muted-foreground">
              Hindi and Hinglish wording of findings was written by the SevoAI team and has not had a native-speaker medical review. Some lines are only available in English.
            </p>
          )}

          {tab === "doctor" ? <DoctorView /> : <ReportBody />}

          <footer className="space-y-3 border-t pt-6 text-sm">
            <p className="font-medium">{L("disclaimer")}</p>
            <p>{pick(report.disclaimer, lang, level)}</p>
            {report.pack_note && <p className="text-xs text-muted-foreground">{report.pack_note}</p>}
          </footer>
        </div>
        <SourceDialog entityId={source} onClose={() => setSource(null)} />
      </div>
    </CaseReportProvider>
  );
}

function ReportBody() {
  const ctx = useCaseReportCtx();
  const { report, lang, level } = ctx;
  const L = (k: string) => label(report, k, lang);
  const authenticity = report.authenticity;
  return (
    <div className="space-y-10">
      {authenticity.length > 0 && (
        <ul className="space-y-1 rounded-md border bg-muted/30 p-3 text-xs" data-testid="authenticity">
          {authenticity.map((a, i) => (
            <li key={i}>{pick(a.text, lang, level)}</li>
          ))}
        </ul>
      )}
      <Section id="summary" title={L("summary")}>
        <ItemList items={report.summary} />
      </Section>
      {report.alerts.length > 0 && (
        <Section id="alerts" title={L("alerts")}>
          <ItemList items={report.alerts} />
        </Section>
      )}
      <Visuals visuals={report.visuals} />
      {report.timeline.length > 0 && (
        <Section id="timeline" title={L("timeline")}>
          <ItemList items={report.timeline} />
        </Section>
      )}
      <Section id="findings" title={L("findings")}>
        {report.findings_by_area.map((a) => (
          <div key={a.area} className="space-y-2">
            <h3 className="text-sm font-medium capitalize text-muted-foreground">{a.area}</h3>
            <ItemList items={a.items} />
          </div>
        ))}
      </Section>
      {report.images.length > 0 && (
        <Section id="images" title={L("images")}>
          <ul className="space-y-3">
            {report.images.map((it, i) => (
              <Line key={i} item={it} />
            ))}
          </ul>
        </Section>
      )}
      {report.labs.length > 0 && (
        <Section id="labs" title={L("labs")}>
          <ItemList items={report.labs} />
        </Section>
      )}
      <Section id="medicines" title={L("medicines")}>
        <ItemList items={report.medicines} empty="No medicines are listed in the records." />
      </Section>
      <Section id="tests" title={L("tests")}>
        <ItemList items={report.tests} />
      </Section>
      {report.usual_practice.length > 0 && (
        <Section id="usual_practice" title={L("usual_practice")}>
          <ul className="space-y-3">
            {report.usual_practice.map((u, i) => (
              <Line key={i} item={u}>
                {typeof u.records_show === "string" && <p className="text-xs text-muted-foreground">In your records: {u.records_show}</p>}
                {typeof u.question === "string" && <p className="text-sm">Ask: {u.question}</p>}
              </Line>
            ))}
          </ul>
        </Section>
      )}
      <Section id="specialist" title={L("specialist")}>
        <ul className="space-y-2 text-sm">
          {report.specialist.who.map((s) => (
            <li key={s.who}>
              <span className="font-medium">{s.who}</span>
              <span className="block text-muted-foreground">{s.why}</span>
            </li>
          ))}
        </ul>
        {report.specialist.bring.length > 0 && (
          <div>
            <h3 className="mb-1 text-sm font-medium">What to bring</h3>
            <ul className="list-disc space-y-1 pl-5 text-sm">
              {report.specialist.bring.map((b) => (
                <li key={b}>{b}</li>
              ))}
            </ul>
          </div>
        )}
      </Section>
      <Section id="gaps" title={L("gaps")}>
        <ItemList items={report.gaps} empty="No gaps were found by the checks." />
      </Section>
      <Section id="questions" title={L("questions")}>
        <div className="grid gap-4 md:grid-cols-2">
          <QuestionList title={L("current_doctor")} questions={report.questions.current} />
          <QuestionList title={L("second_doctor")} questions={report.questions.second} opener={report.questions.second_opener} />
        </div>
      </Section>
      <Section id="seek_help" title={L("seek_help")}>
        <p className="text-sm">{pick(report.seek_help, lang, level)}</p>
        {untranslated(report.seek_help, lang) && <p className="text-xs text-muted-foreground">(English)</p>}
      </Section>
    </div>
  );
}

function DoctorView() {
  const ctx = useCaseReportCtx();
  const dv = ctx.report.doctor_view as Record<string, unknown>;
  const groups: [string, string][] = [
    ["presenting", "Presenting problem"],
    ["timeline", "Timeline"],
    ["symptoms", "Symptoms"],
    ["key_results", "Key results"],
    ["imaging", "Imaging (AI observations are not findings)"],
    ["medicines", "Medicines in the records"],
    ["discrepancies", "Where the records differ"],
    ["gaps", "What is not in the records"],
  ];
  return (
    <div className="space-y-6" data-testid="doctor-view">
      <p className="text-sm text-muted-foreground">A one-page summary to hand to a clinician. Every line comes from the records; nothing here is a diagnosis.</p>
      {groups.map(([key, title]) => {
        const lines = (dv[key] as { id: string; text: string }[] | undefined) ?? [];
        if (!lines.length) return null;
        return (
          <section key={key} className="space-y-1">
            <h2 className="font-heading text-lg text-ink">{title}</h2>
            <ul className="space-y-1.5 text-sm">
              {lines.map((l) => (
                <li key={l.id}>
                  {l.text}
                  <EvidenceInline id={l.id} />
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}

function EvidenceInline({ id }: { id: string }) {
  return <EvidenceChips ids={[id]} max={1} />;
}
