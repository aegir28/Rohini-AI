"use client";

import Link from "next/link";
import { ArrowRight, BookOpenCheck, FileText, Files, Scale } from "lucide-react";
import { EvidenceChip } from "@/components/medical/evidence-chip";
import { FlagMarker } from "@/components/medical/markers";
import { LoadingState } from "@/components/medical/states";
import type { QueryResult } from "@/lib/use-query";
import { buttonVariants } from "@/components/ui/button";
import type { ReportItem } from "@/domain/types";
import {
  useComparison,
  useCrossReview,
  useEvidence,
  usePerspectives,
  useQuestions,
  useReport,
  useSecondOpinion,
  useSynthesis,
} from "@/features/case/hooks";
import { cn } from "@/lib/utils";
import { ImageText } from "@/components/medical/image-evidence";
import { caseHref } from "@/lib/case-routes";

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

/**
 * Loading and failure of one card, in the conversation's own voice. A card that cannot load says so and offers a retry;
 * it never takes the rest of the conversation down with it.
 */
function CardState({ query, title, rows = 1 }: { query: QueryResult<unknown>; title: string; rows?: number }) {
  if (query.status === "loading") return <LoadingState rows={rows} />;
  if (query.status !== "error") return null;
  return (
    <section aria-label={title} role="alert" className="space-y-3 rounded-2xl border border-uncertain/40 bg-uncertain-soft/60 p-4 sm:p-5">
      <h2 className="font-heading text-xl text-ink">{title}</h2>
      <p>I couldn’t load this part just now. Your case is safe.</p>
      <button
        type="button"
        onClick={query.reload}
        className="inline-flex items-center gap-1 rounded-lg border bg-card px-3 py-1.5 text-sm font-medium hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring"
      >
        Try again
      </button>
    </section>
  );
}

/** One result inside the conversation: a heading, a few lines, one way to open the full view. */
export function Card({
  title,
  icon: Icon,
  href,
  hrefLabel,
  children,
}: {
  title: string;
  icon?: typeof FileText;
  href?: string;
  hrefLabel?: string;
  children: React.ReactNode;
}) {
  return (
    <section aria-label={title} className="space-y-3 rounded-2xl border bg-card p-4 sm:p-5">
      <h2 className="flex items-center gap-2 font-heading text-xl text-ink">
        {Icon && <Icon aria-hidden className="size-5 text-primary" />}
        {title}
      </h2>
      <div className="space-y-3 text-base leading-relaxed">{children}</div>
      {href && (
        <Link
          href={href}
          className="inline-flex items-center gap-1 text-sm font-medium text-primary underline-offset-4 hover:underline"
        >
          {hrefLabel ?? "Open"} <ArrowRight aria-hidden className="size-4" />
        </Link>
      )}
    </section>
  );
}

/** A sentence of the summary with its flag and its source chips, exactly as the full report shows it. */
function Sentence({ item }: { item: ReportItem }) {
  return (
    <li className="space-y-1.5">
      <p className="leading-relaxed"><ImageText text={item.text} /></p>
      <div className="flex flex-wrap items-center gap-2">
        {item.flag && <FlagMarker flag={item.flag} />}
        {item.evidenceIds.map((id) => <EvidenceChip key={id} itemId={id} describes={item.text} />)}
      </div>
    </li>
  );
}

/** What was found, and what is still unclear. */
export function SummaryCard({ caseId }: { caseId: string }) {
  const report = useReport(caseId);
  if (report.status !== "success") return <CardState query={report} title="What I found" rows={2} />;
  const section = (n: number) => report.data?.sections.find((s) => s.number === n)?.items.filter((i) => i.kind !== "template") ?? [];
  const yourCase = section(1);
  const found = section(2);
  const unclear = [...section(9), ...section(10)];
  return (
    <div className="space-y-4">
      {yourCase.length > 0 && (
        <Card title="Your case" icon={FileText}>
          <ul className="space-y-3">{yourCase.slice(0, 2).map((i) => <Sentence key={i.id} item={i} />)}</ul>
        </Card>
      )}
      <Card
        title="What I found"
        icon={BookOpenCheck}
        href={caseHref(caseId, "/analysis")}
        hrefLabel="See the full analysis"
      >
        {found.length ? (
          <>
            <p className="text-sm text-muted-foreground">{plural(found.length, "important finding", "important findings")}</p>
            <ul className="space-y-4">{found.slice(0, 3).map((i) => <Sentence key={i.id} item={i} />)}</ul>
          </>
        ) : <p className="text-muted-foreground">Nothing stood out in the reports you added.</p>}
      </Card>
      {unclear.length > 0 && (
        <Card title="What is still unclear" icon={Scale}>
          <p className="text-sm text-muted-foreground">{plural(unclear.length, "thing needs", "things need")} clarification</p>
          <ul className="space-y-4">{unclear.slice(0, 3).map((i) => <Sentence key={i.id} item={i} />)}</ul>
        </Card>
      )}
    </div>
  );
}

/** How much of what was said is backed by the records and by references. */
export function EvidenceCard({ caseId }: { caseId: string }) {
  const evidence = useEvidence(caseId);
  if (evidence.status !== "success") return <CardState query={evidence} title="The evidence behind this" />;
  const claims = (evidence.data?.claims ?? []).filter((c) => !c.removed);
  const supported = claims.filter((c) => c.status === "supported" || c.status === "partially_supported");
  const removed = (evidence.data?.claims ?? []).filter((c) => c.removed).length;
  return (
    <Card title="The evidence behind this" icon={BookOpenCheck} href={caseHref(caseId, "/analysis/evidence")} hrefLabel="See every source">
      {claims.length ? (
        <>
          <p>
            I checked {plural(claims.length, "statement", "statements")} against your reports and published references.{" "}
            {supported.length} {supported.length === 1 ? "is" : "are"} supported at least in part
            {removed ? `, and ${plural(removed, "was", "were")} taken out because the evidence did not hold up` : ""}.
          </p>
          <p className="text-sm text-muted-foreground">
            Every sentence in the summary has a <span className="font-medium">Source</span> chip that shows where it came from.
          </p>
        </>
      ) : <p className="text-muted-foreground">No statements needed outside evidence for this case.</p>}
    </Card>
  );
}

/** The full report. */
export function ReportCard({ caseId }: { caseId: string }) {
  return (
    <Card title="Your report" icon={FileText}>
      <p>A clear, written summary you can read here and take to your appointment.</p>
      <Link href={caseHref(caseId, "/report")} className={cn(buttonVariants({ size: "lg" }), "rounded-2xl")}>
        Read my report <ArrowRight aria-hidden data-icon="inline-end" />
      </Link>
    </Card>
  );
}

/** The personalised questions to ask the doctor. */
export function QuestionsCard({ caseId }: { caseId: string }) {
  const questions = useQuestions(caseId);
  if (questions.status !== "success") return <CardState query={questions} title="Questions worth asking" />;
  const all = questions.data ?? [];
  const first = all.filter((q) => q.priority === 1);
  const shown = (first.length ? first : all).slice(0, 3);
  return (
    <Card title="Questions worth asking" icon={Files} href={caseHref(caseId, "/questions")} hrefLabel="See all questions">
      {shown.length ? (
        <>
          <p className="text-sm text-muted-foreground">
            {plural(all.length, "question", "questions")}
            {first.length ? `, ${first.length} to start with` : ""}
          </p>
          <ul className="space-y-3">
            {shown.map((q) => <li key={q.id} className="border-l-2 border-primary/40 pl-4"><ImageText text={q.text} /></li>)}
          </ul>
        </>
      ) : <p className="text-muted-foreground">No questions came up for this case.</p>}
    </Card>
  );
}

/** Another doctor's opinion, compared with the first. */
export function SecondOpinionCard({ caseId }: { caseId: string }) {
  const so = useSecondOpinion(caseId);
  const comparison = useComparison(caseId);
  if (so.status !== "success") return <CardState query={so} title="Second opinion" />;
  const state = so.data?.status ?? "none";
  const rows = comparison.data?.rows ?? [];
  const differs = rows.filter((r) => r.relationship === "differs" || r.relationship === "changed" || r.relationship === "unresolved").length;
  return (
    <Card title="Second opinion" icon={Scale} href={caseHref(caseId, "/second-opinion")} hrefLabel={state === "ready" ? "See the comparison" : "Add a second opinion"}>
      {state === "none" && <p>Saw another doctor? Add their note and I’ll show where the two opinions agree and where they differ.</p>}
      {state === "processing" && <p role="status">Comparing the two opinions… this takes a moment.</p>}
      {state === "ready" && (
        <p>
          Compared {so.data?.documentName ? `“${so.data.documentName}”` : "the second opinion"} with the first:{" "}
          {rows.length ? `${plural(rows.length, "topic", "topics")}, ${differs} where they differ or are unresolved.` : "no topics to compare."}
        </p>
      )}
    </Card>
  );
}

/** The specialist viewpoints that were consulted, and how many findings each raised. */
export function SpecialistsCard({ caseId }: { caseId: string }) {
  const perspectives = usePerspectives(caseId);
  if (perspectives.status !== "success") return <CardState query={perspectives} title="Specialist viewpoints" />;
  const reports = perspectives.data?.reports ?? [];
  const incomplete = reports.filter((r) => r.status !== "complete").length;
  return (
    <Card title="Specialist viewpoints" icon={Files} href={caseHref(caseId, "/analysis/perspectives")} hrefLabel="Read each viewpoint">
      {reports.length ? (
        <>
          <p>
            {plural(reports.length, "specialist looked", "specialists looked")} at your case from their own angle:
          </p>
          <ul className="space-y-1">
            {/* A viewpoint that could not be completed is listed first and marked, so it is never lost behind the others. */}
            {[...reports.filter((r) => r.status !== "complete"), ...reports.filter((r) => r.status === "complete")].slice(0, 5).map((r) => (
              <li key={r.id} className="flex flex-wrap items-baseline gap-x-2">
                <span className="font-medium">{r.name}</span>
                {r.status !== "complete" ? (
                  <FlagMarker flag="uncertain" label="Couldn’t be completed" />
                ) : (
                  <span className="text-sm text-muted-foreground">{plural(r.findings.length, "finding", "findings")}</span>
                )}
              </li>
            ))}
          </ul>
          {incomplete > 0 && (
            <p className="text-sm text-muted-foreground">
              {plural(incomplete, "viewpoint is", "viewpoints are")} incomplete because some information was missing.
            </p>
          )}
        </>
      ) : <p className="text-muted-foreground">No specialist viewpoints were needed for this case.</p>}
    </Card>
  );
}

/** The reviewer's overall read: where the viewpoints agree, differ or leave something open. */
export function ReviewerCard({ caseId }: { caseId: string }) {
  const synthesis = useSynthesis(caseId);
  const cross = useCrossReview(caseId);
  if (synthesis.status !== "success") return <CardState query={synthesis} title="Putting it together" />;
  const items = synthesis.data?.items ?? [];
  const rows = cross.data?.rows ?? [];
  // Counts come from defined categories only: two perspectives resting on the same record line (agreement), a real
  // conflict (disagreement / medicine conflict) and a gap in the records (missing information). A raw "topics"
  // total mixed all of these together and read as 0 agreements and 0 differences.
  const count = (...kinds: string[]) => rows.filter((r) => kinds.includes(r.relationship)).length;
  const agree = count("agreement");
  const differ = count("disagreement", "medication_conflict");
  const gaps = count("missing_info");
  const parts = [
    agree ? plural(agree, "point", "points") + " where the viewpoints agree" : null,
    differ ? plural(differ, "point", "points") + " where they differ" : null,
    gaps ? plural(gaps, "gap", "gaps") + " in the records" : null,
  ].filter((x): x is string => x !== null);
  return (
    <Card title="Putting it together" icon={Scale} href={caseHref(caseId, "/analysis/summary")} hrefLabel="See the full summary">
      {items.length ? (
        <>
          <p>
            An AI reviewer read all the viewpoints and the evidence together. It is not a doctor, and it does not diagnose or
            advise treatment.
          </p>
          <p className="text-sm text-muted-foreground">
            {parts.length ? `${parts.join("; ")}.` : "No clear agreement or conflict between viewpoints was found; some points need a doctor's view."}
          </p>
        </>
      ) : <p className="text-muted-foreground">Nothing was left to put together for this case.</p>}
    </Card>
  );
}
