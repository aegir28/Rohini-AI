"use client";

import { useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import { AlertOctagon, Copy, X } from "lucide-react";
import type { Card, CaseItem, CaseReport } from "@/domain/case-report";
import { pick, trStr } from "@/domain/case-report";
import { cn } from "@/lib/utils";
import { DashboardProvider, useDashboard } from "./filter";
import { ui } from "./ui-text";
import { VisualCard } from "./visual";

const TONE: Record<Card["tone"], string> = {
  neutral: "border-border",
  attention: "border-[#D55E00]/50",
  good: "border-[#0072B2]/50",
};

/**
 * The report as a dashboard: a row of summary cards, up to seven short points, charts picked from the data, a details
 * area, and the questions. Every part reads one `case_report.v3` document and is shown in the language the person chose
 * for this case, in simple words. A click on a card, a point or a chart filters the rest (click again to undo).
 */
export function Dashboard({ report, caseId, viewerName = "Demo viewer", imageUrls = {} }: { report: CaseReport; caseId: string; viewerName?: string; imageUrls?: Record<string, string> }) {
  if (report.blocked || report.guard.status === "blocked") {
    return (
      <p role="alert" className="rounded-xl border border-amber-500/40 bg-[var(--uncertain-soft)] p-4 text-sm" data-testid="case-report-blocked">
        This review is taking a little longer than usual. We’ll have it ready shortly.
      </p>
    );
  }
  return (
    <DashboardProvider report={report} caseId={caseId} imageUrls={imageUrls}>
      <MotionConfig reducedMotion="user">
        <Body viewerName={viewerName} />
      </MotionConfig>
    </DashboardProvider>
  );
}

function Body({ viewerName }: { viewerName: string }) {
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
      <div className="relative z-10 space-y-8">
        {report.urgent.show && report.urgent.text && (
          <div role="alert" className="flex gap-3 rounded-2xl border-2 border-[var(--urgent)] bg-[var(--urgent-soft)] p-4" data-testid="urgent-banner">
            <AlertOctagon aria-hidden className="mt-0.5 size-6 shrink-0 text-[var(--urgent)]" />
            <div>
              <p className="font-semibold">{ui(lang, "urgent")}</p>
              <p className="text-sm">{pick(report.urgent.text, lang)}</p>
            </div>
          </div>
        )}
        <Cards />
        <FilterBar />
        <Points />
        <Charts />
        <Details />
        <Questions />
        <footer className="space-y-2 border-t pt-6 text-sm">
          <p className="font-medium">{ui(lang, "seekHelp")}</p>
          <p>{pick(report.seek_help, lang)}</p>
          <p className="pt-2 font-medium">{ui(lang, "important")}</p>
          <p>{pick(report.disclaimer, lang)}</p>
          {report.pack_note && <p className="text-xs text-muted-foreground">{report.pack_note}</p>}
        </footer>
      </div>
    </div>
  );
}

function Cards() {
  const { report, lang, select, selection, matches } = useDashboard();
  return (
    <section aria-label="Summary" className="grid grid-cols-2 gap-3 lg:grid-cols-4" data-testid="summary-cards">
      {report.cards.map((c, i) => {
        const label = pick(c.label, lang);
        const value = c.value === null ? null : typeof c.value === "string" ? c.value : pick(c.value, lang);
        const active = selection?.label === label;
        return (
          <motion.button
            key={c.id}
            type="button"
            aria-pressed={active}
            onClick={() => select(label, c.entity_ids)}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: matches(c.entity_ids) || !selection ? 1 : 0.5, y: 0 }}
            transition={{ delay: i * 0.06, duration: 0.35, ease: "easeOut" }}
            whileHover={{ y: -2 }}
            whileTap={{ scale: 0.98 }}
            className={cn("min-h-28 rounded-2xl border bg-card p-4 text-left shadow-sm focus-visible:outline-2 focus-visible:outline-ring", TONE[c.tone], active && "ring-2 ring-primary")}
          >
            <span className="eyebrow block">{label}</span>
            <span className="mt-1 block font-heading text-xl leading-tight text-ink sm:text-2xl">{value ?? "-"}</span>
            {c.hint && <span className="mt-1 block text-xs text-muted-foreground">{pick(c.hint, lang)}</span>}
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
            <span className="rounded-full bg-accent px-3 py-1 font-medium">{selection.label}</span>
            <button type="button" onClick={clear} className="inline-flex min-h-9 items-center gap-1 rounded-full border px-3 hover:bg-muted">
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

function Points() {
  const { report, lang, select, selection, matches } = useDashboard();
  const points = report.bullets.slice(0, 7);
  if (!points.length) return null;
  return (
    <section aria-labelledby="pts" className="space-y-3">
      <h2 id="pts" className="font-heading text-xl text-ink">{ui(lang, "points")}</h2>
      <ul className="space-y-2" data-testid="short-points">
        {points.map((b, i) => {
          const text = pick(b.text, lang);
          return (
            <motion.li key={i} initial={{ opacity: 0, x: -8 }} animate={{ opacity: !selection || matches(b.evidence as string[]) ? 1 : 0.35, x: 0 }} transition={{ delay: 0.15 + i * 0.05, duration: 0.3 }}>
              <button type="button" onClick={() => select(text.slice(0, 40), b.evidence as string[])} className="flex w-full items-start gap-3 rounded-xl p-2 text-left text-base leading-snug hover:bg-muted/60">
                <span aria-hidden className="mt-2 size-2 shrink-0 rounded-full bg-primary" />
                <span>{text}</span>
              </button>
            </motion.li>
          );
        })}
      </ul>
    </section>
  );
}

function Charts() {
  const { report, lang } = useDashboard();
  if (!report.visuals.length) return null;
  return (
    <section aria-labelledby="charts" className="space-y-3">
      <h2 id="charts" className="font-heading text-xl text-ink">{ui(lang, "charts")}</h2>
      <div className="grid gap-4 md:grid-cols-2" data-testid="case-visuals">
        {report.visuals.map((v, i) => (
          <motion.div key={v.viz_id} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.07, duration: 0.4 }} className={v.type === "swimlane_timeline" || v.type === "conflict_cards" || v.type === "image_viewer" ? "md:col-span-2" : undefined}>
            <VisualCard spec={v} />
          </motion.div>
        ))}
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
      <h2 id="det" className="font-heading text-xl text-ink">{ui(lang, "details")}</h2>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div key={selection?.label ?? "all"} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }} className="space-y-3" data-testid="details">
          {groups.map((g) => {
            const list = shown.filter((r) => r.group === g);
            if (!list.length) return null;
            return (
              <details key={g} open={!!selection || g === "discuss"} className="group rounded-2xl border bg-card p-4">
                <summary className="cursor-pointer font-medium">{ui(lang, g === "usual" ? "usual" : g)} <span className="text-muted-foreground">({list.length})</span></summary>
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
            <details className="rounded-2xl border bg-card p-4">
              <summary className="cursor-pointer font-medium">{ui(lang, "specialist")}</summary>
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
  const [copied, setCopied] = useState(false);
  if (!questions.length) return null;
  const lines = questions.map((q, i) => `${i + 1}. ${trStr(q.text, q.i18n, lang)}`);
  const text = [opener, ...lines].filter(Boolean).join("\n");
  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }} className="rounded-2xl border bg-card p-4 shadow-sm">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h3 className="font-medium text-ink">{title}</h3>
        <button
          type="button"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(text);
              setCopied(true);
              setTimeout(() => setCopied(false), 2000);
            } catch {
              setCopied(false);
            }
          }}
          className="inline-flex min-h-10 items-center gap-1.5 rounded-full border px-3 text-sm font-medium hover:bg-muted"
        >
          <Copy aria-hidden className="size-4" /> {copied ? ui(lang, "copied") : ui(lang, "copy")}
        </button>
      </div>
      {opener && <p className="mb-3 rounded-xl bg-muted/60 p-3 text-sm italic">{opener}</p>}
      <ol className="list-decimal space-y-3 pl-5 text-sm leading-relaxed">
        {questions.map((q) => (
          <li key={q.id}>{trStr(q.text, q.i18n, lang)}</li>
        ))}
      </ol>
    </motion.div>
  );
}

function Questions() {
  const { report, lang } = useDashboard();
  const q = report.questions;
  return (
    <section aria-labelledby="qs" className="space-y-3">
      <h2 id="qs" className="font-heading text-xl text-ink">{ui(lang, "questions")}</h2>
      <div className="grid gap-4 md:grid-cols-2" data-testid="question-cards">
        <QuestionCard title={ui(lang, "current")} questions={q.current} />
        <QuestionCard title={ui(lang, "second")} questions={q.second} opener={trStr(q.second_opener, q.second_opener_i18n, lang)} />
      </div>
    </section>
  );
}
