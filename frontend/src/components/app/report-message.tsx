"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRight, Check, ChevronDown, Copy } from "lucide-react";
import { FindingLabelPill } from "@/components/app/finding-label";
import { ImageText } from "@/components/medical/image-evidence";
import { EvidenceChip } from "@/components/medical/evidence-chip";
import { LoadingState } from "@/components/medical/states";
import { BookDoctorButton } from "@/components/report/book-doctor-button";
import { buttonVariants } from "@/components/ui/button";
import { EMERGENCY_NUMBERS } from "@/config/brand";
import { pick, type Lang } from "@/domain/case-report";
import type { ReportItem } from "@/domain/types";
import { useCase, useCaseReport, useQuestions, useReport } from "@/features/case/hooks";
import { ta } from "@/i18n/app-text";
import { findingLabel, questionsText } from "@/lib/app/ui-logic";
import { caseHref } from "@/lib/case-routes";
import { cn } from "@/lib/utils";

/**
 * Where each part of the report comes from. The report has twelve fixed sections; people see them in this order:
 * the summary (your case), then what was found (the findings, tests, what needs attention, medicines, what is unclear).
 */
const SUMMARY_SECTIONS = [1];
const FINDING_SECTIONS = [2, 4, 8, 3, 5];
/** The message in the chat is a glance: the full list lives behind "Open the full report". */
const MAX_FINDINGS = 3;
/** The main screen shows the top few; the full list is in the full report. */
const MAX_QUESTIONS = 3;

const real = (i: ReportItem) => i.kind !== "template";

/** One finding: its label (how sure the line is), the line, and a button that opens the evidence in a bottom sheet. */
export function FindingRow({ item, lang }: { item: ReportItem; lang: Lang }) {
  const label = findingLabel(item);
  const target = item.id ?? item.evidenceIds[0];
  return (
    <li className="space-y-1.5 border-b border-border/60 py-3 last:border-b-0" data-testid="finding-row" data-label={label}>
      <FindingLabelPill label={label} lang={lang} />
      <p className="text-base leading-snug"><ImageText text={item.text} /></p>
      {target && <EvidenceChip itemId={target} label={ta("report.evidence", {}, lang)} describes={item.text} />}
    </li>
  );
}

/** The urgent note, only when the report has one. Always first, with 112 / 108. */
function UrgentNote({ text, lang }: { text: string | null; lang: Lang }) {
  return (
    <section role="alert" aria-label={ta("label.urgent", {}, lang)} data-testid="urgent-note" className="space-y-3 rounded-xl border-2 border-urgent/40 bg-urgent-soft p-4">
      <FindingLabelPill label="urgent" lang={lang} />
      {text && <p className="text-base">{text}</p>}
      <p className="text-base font-medium">
        {EMERGENCY_NUMBERS.map((n, i) => (
          <span key={n}>
            {i > 0 && " / "}
            <a href={`tel:${n}`} className="underline underline-offset-4">{n}</a>
          </span>
        ))}
        {" · "}
        {ta("safety.call", {}, lang)}
      </p>
    </section>
  );
}

function Failed({ lang, onRetry }: { lang: Lang; onRetry: () => void }) {
  return (
    <div role="alert" className="space-y-3 rounded-xl border border-uncertain/40 bg-uncertain-soft/60 p-4">
      <p>{ta("state.loadFailed", {}, lang)}</p>
      <button type="button" onClick={onRetry} className="inline-flex min-h-12 items-center rounded-full border bg-card px-5 text-base font-medium hover:bg-card-raised focus-visible:outline-2 focus-visible:outline-ring">
        {ta("state.tryAgain", {}, lang)}
      </button>
    </div>
  );
}

/** The top questions to ask the doctor (most important first), with Copy. */
export function QuestionsCard({ caseId, lang }: { caseId: string; lang: Lang }) {
  const questions = useQuestions(caseId);
  const [copied, setCopied] = useState(false);
  const [open, setOpen] = useState(true);
  if (questions.status === "loading") return <LoadingState rows={1} />;
  if (questions.status === "error") return <Failed lang={lang} onRetry={questions.reload} />;
  const all = [...(questions.data ?? [])].sort((a, b) => a.priority - b.priority);
  if (all.length === 0) return null;
  const shown = all.slice(0, MAX_QUESTIONS);
  const heading = shown.length === 1 ? ta("report.questions.one", {}, lang) : ta("report.questions.many", { n: shown.length }, lang);
  const text = questionsText(ta("report.shareTitle", {}, lang), shown.map((q) => q.text));

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      /* clipboard unavailable: the text is on screen to select */
    }
  };

  const action =
    "inline-flex min-h-12 items-center gap-2 rounded-full border border-border-strong bg-card px-5 text-base font-medium hover:bg-card-raised focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";

  return (
    <section aria-label={heading} className="space-y-3 rounded-xl border bg-card p-4" data-testid="questions-card">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="flex min-h-12 w-full items-center justify-between gap-3 text-left text-lg text-ink focus-visible:outline-2 focus-visible:outline-ring"
      >
        <span>{heading}</span>
        <ChevronDown aria-hidden className={cn("size-5 shrink-0 transition-transform", open && "rotate-180")} />
        <span className="sr-only">{open ? ta("report.hideQuestions", {}, lang) : ta("report.showQuestions", {}, lang)}</span>
      </button>
      {open && (
        <>
          <ol className="list-decimal space-y-3 pl-6 marker:text-muted-foreground">
            {shown.map((q) => <li key={q.id} className="pl-1 text-base"><ImageText text={q.text} /></li>)}
          </ol>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={() => void copy()} className={action}>
              {copied ? <Check aria-hidden className="size-5" /> : <Copy aria-hidden className="size-5" />}
              {copied ? ta("report.copied", {}, lang) : ta("report.copy", {}, lang)}
            </button>
          </div>
          <span role="status" aria-live="polite" className="sr-only">{copied ? ta("report.copied", {}, lang) : ""}</span>
        </>
      )}
    </section>
  );
}

/**
 * The report arrives as one message in the thread. The main view is short: the urgent note (only when there is one), the
 * summary, the top questions and ONE Book button. Findings and the full report sit behind one closed "More details".
 */
export function ReportMessage({ caseId, lang }: { caseId: string; lang: Lang }) {
  const report = useReport(caseId);
  const caseReport = useCaseReport(caseId);
  const current = useCase(caseId).data;
  const partial = current?.status === "partial";
  const runId = current?.runId;

  if (report.status === "loading") return <LoadingState rows={3} />;
  if (report.status === "error") return <Failed lang={lang} onRetry={report.reload} />;

  const items = (numbers: number[]) =>
    numbers.flatMap((n) => report.data?.sections.find((s) => s.number === n)?.items.filter(real) ?? []);
  const summary = items(SUMMARY_SECTIONS).slice(0, 1);
  const findings = items(FINDING_SECTIONS);
  const urgent = caseReport.data?.urgent;
  const urgentText = urgent?.show && urgent.text ? pick(urgent.text, lang) : null;

  return (
    <div className="space-y-5" data-testid="report-message">
      {urgent?.show && <UrgentNote text={urgentText} lang={lang} />}

      <section aria-label={ta("report.title", {}, lang)} className="space-y-3">
        <h2 className="serif-title text-2xl text-ink">{ta("report.title", {}, lang)}</h2>
        {summary.map((i) => (
          <p key={i.id} className="text-base leading-relaxed"><ImageText text={i.text} /></p>
        ))}
      </section>

      <QuestionsCard caseId={caseId} lang={lang} />

      <BookDoctorButton caseId={caseId} runId={runId} lang={lang} />

      <details className="rounded-2xl border bg-card" data-testid="more-details">
        <summary className="cursor-pointer list-none px-4 py-3 text-lg text-ink">{ta("report.moreDetails", {}, lang)}</summary>
        <div className="space-y-5 px-4 pb-4">
          <section aria-label={ta("report.findings", {}, lang)} className="space-y-3">
            <h3 className="text-xl text-ink">{ta("report.findings", {}, lang)}</h3>
            {findings.length > 0 ? (
              <ul>{findings.slice(0, MAX_FINDINGS).map((i) => <FindingRow key={i.id} item={i} lang={lang} />)}</ul>
            ) : (
              <p className="text-base text-muted-foreground" data-testid={partial ? "report-incomplete" : undefined}>{ta(partial ? "report.incomplete" : "report.noFindings", {}, lang)}</p>
            )}
            {findings.length > MAX_FINDINGS && (
              <p className="text-sm text-muted-foreground" data-testid="more-findings">
                {ta("report.moreFindings", { n: findings.length - MAX_FINDINGS }, lang)}
              </p>
            )}
          </section>
          <Link
            href={caseHref(caseId, "/report")}
            className={cn(buttonVariants({ variant: "outline", size: "lg" }), "h-14 w-full rounded-2xl text-base sm:w-auto")}
          >
            {ta("report.fullReport", {}, lang)} <ArrowRight aria-hidden className="size-5" />
          </Link>
        </div>
      </details>

      <p className="text-sm text-muted-foreground" data-testid="not-a-doctor">{ta("report.notDoctor", {}, lang)}</p>
    </div>
  );
}
