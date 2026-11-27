"use client";

import { useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import { AlertOctagon, Check, Copy, X } from "lucide-react";
import type { Card, CaseItem, CaseReport, VizSpec } from "@/domain/case-report";
import { pick, trStr } from "@/domain/case-report";
import { cn } from "@/lib/utils";
import { DashboardProvider, useDashboard } from "./filter";
import { ui } from "./ui-text";
import { MissingRecords, NextStepsSimple, PrescriptionDetails, SimpleView, TeamFindings, TestsDetails, UrgentHelp } from "./simple-view";
import { VisualCard } from "./visual";
import { t } from "@/i18n";

/** The design's motion: one ease, 40 ms stagger, cards rise 8 px. */
const EASE = [0.22, 1, 0.36, 1] as const;
const rise = (i = 0) => ({ initial: { opacity: 0, y: 8 }, animate: { opacity: 1, y: 0 }, transition: { delay: i * 0.04, duration: 0.45, ease: EASE } });

/** Status colours are only a small dot (always with words beside it), never a filled card. */
const DOT: Record<Card["tone"], string> = { neutral: "bg-info", attention: "bg-watch", good: "bg-ok" };
const EDGE: Record<string, string> = { discuss: "border-l-watch", tests: "border-l-watch", medicines: "border-l-info", usual: "border-l-info" };

/**
 * The report as a dashboard: a row of summary cards, up to seven short points, charts picked from the data, a details
 * area, and the questions. Every part reads one `case_report.v3` document and is shown in the language the person chose
 * for this case, in simple words. A click on a card, a point or a chart filters the rest (click again to undo).
 */
export function Dashboard({ report, caseId, viewerName = "You", imageUrls = {}, checksOpen, hideQuestions, hideUrgent }: { report: CaseReport; caseId: string; viewerName?: string; imageUrls?: Record<string, string>; checksOpen?: boolean; hideQuestions?: boolean; hideUrgent?: boolean }) {
  if (report.blocked || report.guard.status === "blocked") {
    return (
      <p role="alert" className="rounded-xl border border-watch/50/40 bg-[var(--uncertain-soft)] p-4 text-sm" data-testid="case-report-blocked">
        {t("dash.slow")}
      </p>
    );
  }
  return (
    <DashboardProvider report={report} caseId={caseId} imageUrls={imageUrls}>
      <MotionConfig reducedMotion="user">
        <Body viewerName={viewerName} checksOpen={checksOpen} hideQuestions={hideQuestions} hideUrgent={hideUrgent} />
      </MotionConfig>
    </DashboardProvider>
  );
}

/** The urgent banner (only when the report has an urgent note). The Result page shows it above everything; the dashboard shows it itself otherwise. */
export function UrgentBanner({ report }: { report: CaseReport }) {
  if (!report.urgent.show || !report.urgent.text) return null;
  return (
    <div role="alert" className="surface flex gap-3 border-l-[3px] border-l-alert p-4 sm:p-6" data-testid="urgent-banner">
      <AlertOctagon aria-hidden className="mt-0.5 size-6 shrink-0 text-alert" />
      <div>
        <p className="font-semibold">{ui(report.lang, "urgent")}</p>
        <p className="text-sm">{pick(report.urgent.text, report.lang)}</p>
      </div>
    </div>
  );
}

function Body({ viewerName, checksOpen, hideQuestions, hideUrgent }: { viewerName: string; checksOpen?: boolean; hideQuestions?: boolean; hideUrgent?: boolean }) {
  const { report, lang, caseId } = useDashboard();
  const watermark = `${viewerName} · ${caseId.slice(0, 8)}`;
  return (
    <div className="relative" data-testid="case-report">
      {/* Light watermark: the viewer's name and the case id. A deterrent, not a lock. */}
      <div aria-hidden className="pointer-events-none fixed inset-0 z-0 overflow-hidden select-none" data-testid="watermark">
        <div className="absolute -inset-1/2 grid rotate-[-24deg] grid-cols-4 gap-x-24 gap-y-28 text-xs text-foreground opacity-[0.045]">
          {Array.from({ length: 48 }, (_, i) => (
            <span key={i}>{watermark}</span>
          ))}
        </div>
      </div>
      <div className="relative z-10 space-y-7">
        {!hideUrgent && <UrgentBanner report={report} />}
        {!report.default_sections.includes("prescription") && <Notes />}
        <SimpleView />
        <NextStepsSimple />
        <MissingRecords />
        {!hideQuestions && <Questions />}
        <UrgentHelp />
        <Checks initiallyOpen={checksOpen} />
        {/* The safety disclaimer is shown once, in the page's persistent bar; the printed copy carries its own. */}
        {report.pack_note && (
          <footer className="border-t pt-6 text-xs text-faint">
            <p>{report.pack_note}</p>
          </footer>
        )}
      </div>
    </div>
  );
}

const CHECKS_KEY = "sevoai.showChecks";

/** Everything about how Rohini AI checked the case, behind one toggle that is closed by default (the choice is remembered). */
function Checks({ initiallyOpen }: { initiallyOpen?: boolean }) {
  const { lang } = useDashboard();
  const [open, setOpen] = useState(() => {
    if (initiallyOpen !== undefined) return initiallyOpen;
    try {
      return typeof window !== "undefined" && window.localStorage.getItem(CHECKS_KEY) === "1";
    } catch {
      return false;
    }
  });
  const flip = () => {
    setOpen((o) => {
      try {
        window.localStorage.setItem(CHECKS_KEY, o ? "0" : "1");
      } catch {
        /* the choice is a convenience only */
      }
      return !o;
    });
  };
  return (
    <section aria-label={ui(lang, "showChecks")} className="space-y-6 border-t pt-6" data-testid="checks">
      <button type="button" onClick={flip} aria-expanded={open} aria-controls="checks-body" className="min-h-11 rounded-full border border-foreground/40 px-5 text-sm font-medium transition-colors hover:bg-foreground/5" data-testid="checks-toggle">
        {ui(lang, open ? "hideChecks" : "showChecks")}
      </button>
      {open ? (
        <div id="checks-body" className="space-y-8 sm:space-y-10" data-testid="checks-body">
          <p className="text-sm text-muted-foreground">{ui(lang, "checksNote")}</p>
          <TeamFindings which="details" />
          <TestsDetails />
          <PrescriptionDetails />
          <Cards />
          <FilterBar />
          <Understanding />
          <Points />
          <Charts />
          <Details />
        </div>
      ) : null}
    </section>
  );
}

function Cards() {
  const { report, lang, select, selection, matches } = useDashboard();
  return (
    <section aria-label={t("dash.summary")} className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4" data-testid="summary-cards">
      {report.cards.map((c, i) => {
        const label = pick(c.label, lang);
        const value = c.value === null ? null : typeof c.value === "string" ? c.value : pick(c.value, lang);
        const active = selection?.label === label;
        const isNumber = value !== null && /^\d+$/.test(value);
        return (
          <motion.button
            key={c.id}
            type="button"
            aria-pressed={active}
            onClick={() => select(label, c.entity_ids)}
            {...rise(i)}
            animate={{ opacity: matches(c.entity_ids) || !selection ? 1 : 0.5, y: 0 }}
            whileTap={{ scale: 0.98 }}
            className={cn("surface min-h-32 p-4 text-left transition-colors duration-200 hover:bg-card-raised focus-visible:outline-2 focus-visible:outline-ring sm:p-6", active && "bg-accent ring-2 ring-primary")}
          >
            <span className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
              <span aria-hidden className={cn("size-2 rounded-full", DOT[c.tone])} />
              {label}
            </span>
            <span className={cn("mt-2 block font-heading text-ink", isNumber ? "tabular text-[2rem] font-semibold leading-[1.1]" : "text-xl font-medium leading-tight sm:text-2xl")}>{value ?? "-"}</span>
            {c.items.length > 0 ? (
              <span className="mt-1 block text-sm text-muted-foreground" data-testid={`card-items-${c.id}`}>
                {c.items.slice(0, 3).join(" · ")}
                {c.items.length > 3 ? ` · +${c.items.length - 3}` : ""}
              </span>
            ) : (
              c.hint && <span className="mt-1 block text-sm text-muted-foreground">{pick(c.hint, lang)}</span>
            )}
          </motion.button>
        );
      })}
    </section>
  );
}

function FilterBar() {
  const { selection, clear, lang } = useDashboard();
  return (
    <div className="min-h-9" aria-live="polite">
      <AnimatePresence initial={false} mode="wait">
        {selection ? (
          <motion.div key="on" initial={{ opacity: 0, y: -4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} className="flex flex-wrap items-center gap-2 text-sm" data-testid="filter-bar">
            <span className="text-muted-foreground">{ui(lang, "showing")}:</span>
            <span className="rounded-full bg-accent px-3 py-1 font-medium text-primary">{selection.label}</span>
            <button type="button" onClick={clear} className="inline-flex min-h-11 items-center gap-1 rounded-full border border-foreground/40 px-4 hover:bg-foreground/5">
              <X aria-hidden className="size-3.5" /> {ui(lang, "clear")}
            </button>
          </motion.div>
        ) : (
          <motion.p key="off" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="text-xs text-muted-foreground">
            {ui(lang, "tapHint")}
          </motion.p>
        )}
      </AnimatePresence>
    </div>
  );
}

/** What Rohini AI found, in simple words, before anything is asked: tests, prescription, scans, timeline, unknowns. */
function Understanding() {
  const { report, lang, select, selection, matches } = useDashboard();
  const blocks = report.understanding;
  if (!blocks.length) return null;
  return (
    <section aria-labelledby="found" className="space-y-3 sm:space-y-4">
      <h2 id="found" className="font-heading text-[1.75rem] font-medium text-ink">{ui(lang, "found")}</h2>
      <div className="grid gap-3 sm:gap-4 lg:grid-cols-2" data-testid="understanding">
        {blocks.map((b, i) => {
          const title = typeof b.title === "string" ? b.title : "";
          const ev = b.evidence as string[];
          return (
            <motion.div key={String(b.block ?? i)} {...rise(i)} animate={{ opacity: !selection || matches(ev) ? 1 : 0.4, y: 0 }}>
              <button type="button" onClick={() => select(title, ev)} className="surface block h-full w-full space-y-1 p-4 text-left transition-colors duration-200 hover:bg-card-raised sm:p-6">
                <span className="block text-xl font-medium text-ink">{title}</span>
                <span className="block text-base leading-snug">{pick(b.text, lang)}</span>
              </button>
            </motion.div>
          );
        })}
      </div>
    </section>
  );
}

/** A calm note to the person (never a question for a doctor), for example an unreadable part of a prescription. */
function Notes() {
  const { report, lang } = useDashboard();
  if (!report.notes.length) return null;
  return (
    <ul className="space-y-2" data-testid="notes">
      {report.notes.map((n, i) => (
        <li key={i} role="note" className="surface border-l-[3px] border-l-info bg-card-raised p-4 text-base">
          {pick(n.text, lang)}
        </li>
      ))}
    </ul>
  );
}

function Points() {
  const { report, lang, select, selection, matches } = useDashboard();
  const points = report.bullets.slice(0, 7);
  if (!points.length) return null;
  return (
    <section aria-labelledby="pts" className="space-y-3">
      <h2 id="pts" className="font-heading text-[1.75rem] font-medium text-ink">{ui(lang, "points")}</h2>
      <ul className="space-y-2" data-testid="short-points">
        {points.map((b, i) => {
          const text = pick(b.text, lang);
          return (
            <motion.li key={i} initial={{ opacity: 0, x: -8 }} animate={{ opacity: !selection || matches(b.evidence as string[]) ? 1 : 0.35, x: 0 }} transition={{ delay: 0.15 + i * 0.04, duration: 0.4, ease: EASE }}>
              <button type="button" onClick={() => select(text.slice(0, 40), b.evidence as string[])} className="flex w-full items-start gap-3 rounded-2xl p-3 text-left text-base leading-snug transition-colors duration-150 hover:bg-card-raised">
                <span aria-hidden className="mt-2 size-2 shrink-0 rounded-full bg-accent-foreground/0 ring-2 ring-primary" />
                <span>
                  {text}
                  {Array.isArray(b.items) && b.items.length > 0 && (
                    <span className="mt-0.5 block text-sm text-muted-foreground">{(b.items as string[]).join(", ")}</span>
                  )}
                </span>
              </button>
            </motion.li>
          );
        })}
      </ul>
    </section>
  );
}

const SNAPSHOT = new Set<VizSpec["type"]>(["range_bullets", "donut", "trend_line", "symptom_line", "bar_compare"]);
const RECORDS = new Set<VizSpec["type"]>(["conflict_cards", "status_checklist"]);
const WHERE = new Set<VizSpec["type"]>(["body_map"]);

/** The dashboard grid: health snapshot + records check, then the timeline, then body map + documents. */
function Charts() {
  const { report, lang } = useDashboard();
  const v = report.visuals;
  if (!v.length) return null;
  const snapshot = v.filter((x) => SNAPSHOT.has(x.type));
  const records = v.filter((x) => RECORDS.has(x.type));
  const timeline = v.filter((x) => x.type === "swimlane_timeline");
  const where = v.filter((x) => WHERE.has(x.type));
  const documents = v.filter((x) => !SNAPSHOT.has(x.type) && !RECORDS.has(x.type) && !WHERE.has(x.type) && x.type !== "swimlane_timeline");
  const pair = (left: VizSpec[], right: VizSpec[], start: number) => {
    if (!left.length && !right.length) return null;
    return (
      <div className={cn("grid gap-4 sm:gap-6", left.length && right.length && "lg:grid-cols-2")}>
        {[left, right].map((col, c) =>
          col.length ? (
            <div key={c} className="space-y-4 sm:space-y-6">
              {col.map((x, i) => (
                <motion.div key={x.viz_id} {...rise(start + c * 2 + i)}>
                  <VisualCard spec={x} />
                </motion.div>
              ))}
            </div>
          ) : null,
        )}
      </div>
    );
  };
  return (
    <section aria-labelledby="charts" className="space-y-4 sm:space-y-6">
      <h2 id="charts" className="font-heading text-[1.75rem] font-medium text-ink">{ui(lang, "charts")}</h2>
      <div className="space-y-4 sm:space-y-6" data-testid="case-visuals">
        {pair(snapshot, records, 0)}
        {timeline.map((x, i) => (
          <motion.div key={x.viz_id} {...rise(4 + i)}>
            <VisualCard spec={x} />
          </motion.div>
        ))}
        {pair(where, documents, 6)}
      </div>
    </section>
  );
}

type Row = { key: string; group: string; text: string; ask?: string; evidence: string[] };

function rows(report: CaseReport, lang: CaseReport["lang"]): Row[] {
  const out: Row[] = [];
  const add = (group: string, items: CaseItem[], extra?: (i: CaseItem) => Partial<Row>) =>
    items.forEach((it, n) => out.push({ key: `${group}${n}`, group, text: pick(it.text, lang), evidence: it.evidence as string[], ...extra?.(it) }));
  add("discuss", [...report.alerts, ...report.gaps]);
  add("tests", report.tests);
  add("medicines", report.medicines);
  add("usual", report.usual_practice, (u) => ({ ask: typeof u.question === "string" ? u.question : undefined }));
  return out;
}

function Details() {
  const { report, lang, selection, matches } = useDashboard();
  const all = rows(report, lang);
  const shown = selection ? all.filter((r) => matches(r.evidence)) : all;
  const groups = ["discuss", "tests", "medicines", "usual"] as const;
  return (
    <section aria-labelledby="det" className="space-y-3">
      <h2 id="det" className="font-heading text-[1.75rem] font-medium text-ink">{ui(lang, "details")}</h2>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div key={selection?.label ?? "all"} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }} className="space-y-3" data-testid="details">
          {groups.map((g) => {
            const list = shown.filter((r) => r.group === g);
            if (!list.length) return null;
            return (
              <details key={g} open={!!selection || g === "discuss"} className={cn("surface group border-l-[3px] p-4 sm:p-6", EDGE[g])}>
                <summary className="cursor-pointer text-xl font-medium">{ui(lang, g === "usual" ? "usual" : g)} <span className="text-muted-foreground">({list.length})</span></summary>
                <ul className="mt-3 space-y-3 text-sm">
                  {list.map((r) => (
                    <li key={r.key}>
                      {r.text}
                      {r.ask && <span className="mt-1 block text-muted-foreground">{ui(lang, "askLabel")}: {r.ask}</span>}
                    </li>
                  ))}
                </ul>
              </details>
            );
          })}
          {!selection && report.specialist.who.length > 0 && (
            <details className="surface border-l-[3px] border-l-info p-4 sm:p-6">
              <summary className="cursor-pointer text-xl font-medium">{ui(lang, "specialist")}</summary>
              <ul className="mt-3 space-y-2 text-sm">
                {report.specialist.who.map((s) => (
                  <li key={s.who}>
                    <span className="font-medium">{s.who}</span>
                    <span className="block text-muted-foreground">{trStr(s.why, s.why_i18n, lang)}</span>
                  </li>
                ))}
              </ul>
              {report.specialist.bring.length > 0 && (
                <>
                  <p className="mt-3 text-sm font-medium">{ui(lang, "bring")}</p>
                  <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">
                    {report.specialist.bring.map((b, i) => (
                      <li key={i}>{lang === "en" ? b : (report.specialist.bring_i18n?.[lang]?.[i] || b)}</li>
                    ))}
                  </ul>
                </>
              )}
            </details>
          )}
          {selection && shown.length === 0 && <p className="text-sm text-muted-foreground">{ui(lang, "nothing")}</p>}
        </motion.div>
      </AnimatePresence>
    </section>
  );
}

function QuestionCard({ title, questions, opener }: { title: string; questions: CaseReport["questions"]["current"]; opener?: string }) {
  const { lang } = useDashboard();
  const [copied, setCopied] = useState<string | null>(null);
  if (!questions.length) return null;
  const lines = questions.map((q) => trStr(q.text, q.i18n, lang));
  const copy = async (key: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(key);
      setTimeout(() => setCopied((c) => (c === key ? null : c)), 2000);
    } catch {
      setCopied(null);
    }
  };
  const all = [opener, ...lines.map((l, i) => `${i + 1}. ${l}`)].filter(Boolean).join("\n");
  return (
    <div className="space-y-3 sm:space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-xl font-medium text-ink">{title}</h3>
        <button type="button" onClick={() => void copy("all", all)} className="inline-flex min-h-11 items-center gap-1.5 rounded-full border border-foreground/40 px-4 text-sm font-medium transition-colors hover:bg-foreground/5">
          <Copy aria-hidden className="size-4" /> {copied === "all" ? ui(lang, "copied") : ui(lang, "copy")}
        </button>
      </div>
      {opener && <p className="surface bg-card-raised p-4 text-base italic">{opener}</p>}
      <ol className="space-y-2" data-testid="question-list">
        {questions.map((q, i) => (
          <motion.li key={q.id} {...rise(i)} className="surface flex items-start gap-3 p-3 sm:p-4">
            <span aria-hidden className="tabular grid size-8 shrink-0 place-items-center rounded-full bg-accent text-sm font-medium text-primary">{i + 1}</span>
            <p className="flex-1 text-base leading-snug">{lines[i]}</p>
            <button type="button" aria-label={`${ui(lang, "copy")} ${i + 1}`} onClick={() => void copy(q.id, lines[i])} className="grid size-9 shrink-0 place-items-center rounded-full text-muted-foreground transition-colors hover:bg-card-raised hover:text-foreground">
              {copied === q.id ? <Check aria-hidden className="size-4 text-ok" /> : <Copy aria-hidden className="size-4" />}
            </button>
          </motion.li>
        ))}
      </ol>
    </div>
  );
}

function Questions() {
  const { report, lang } = useDashboard();
  const q = report.questions;
  const [tab, setTab] = useState<"current" | "second">("current");
  return (
    <section aria-labelledby="qs" className="space-y-4 sm:space-y-6">
      <h2 id="qs" className="font-heading text-2xl font-medium text-ink">{ui(lang, "questions")}</h2>
      <div role="tablist" aria-label={ui(lang, "questions")} className="grid grid-cols-2 gap-1 rounded-full bg-card-raised p-1 sm:inline-grid" data-testid="question-tabs">
        {(["current", "second"] as const).map((t) => (
          <button
            key={t}
            role="tab"
            type="button"
            aria-selected={tab === t}
            onClick={() => setTab(t)}
            className={cn("min-h-11 rounded-full px-4 text-sm font-medium transition-colors duration-200 sm:px-6", tab === t ? "bg-accent text-primary" : "text-muted-foreground hover:text-foreground")}
          >
            {ui(lang, t)}
          </button>
        ))}
      </div>
      <div data-testid="question-cards">
        {tab === "current" ? (
          <QuestionCard title={ui(lang, "current")} questions={q.current} />
        ) : (
          <QuestionCard title={ui(lang, "second")} questions={q.second} opener={trStr(q.second_opener, q.second_opener_i18n, lang)} />
        )}
      </div>
    </section>
  );
}
