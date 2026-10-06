"use client";

import Link from "next/link";
import { ArrowRight, BookOpenCheck, FileText, Files, Scale } from "lucide-react";
import { EvidenceChip } from "@/components/medical/evidence-chip";
import { FlagMarker } from "@/components/medical/markers";
import { LoadingState } from "@/components/medical/states";
import { buttonVariants } from "@/components/ui/button";
import type { ReportItem } from "@/domain/types";
import { useComparison, useEvidence, useQuestions, useReport, useSecondOpinion } from "@/features/case/hooks";
import { cn } from "@/lib/utils";

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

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
      <p className="leading-relaxed">{item.text}</p>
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
  if (report.status === "loading") return <LoadingState rows={2} />;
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
        href={`/cases/${caseId}/analysis`}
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
  if (evidence.status === "loading") return <LoadingState rows={1} />;
  const claims = (evidence.data?.claims ?? []).filter((c) => !c.removed);
  const supported = claims.filter((c) => c.status === "supported" || c.status === "partially_supported");
  const removed = (evidence.data?.claims ?? []).filter((c) => c.removed).length;
  return (
    <Card title="The evidence behind this" icon={BookOpenCheck} href={`/cases/${caseId}/analysis/evidence`} hrefLabel="See every source">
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
      <p>A clear, written summary you can read, print or save to take to your appointment.</p>
      <Link href={`/cases/${caseId}/report`} className={cn(buttonVariants({ size: "lg" }), "rounded-2xl")}>
        Read my report <ArrowRight aria-hidden data-icon="inline-end" />
      </Link>
    </Card>
  );
}

/** The personalised questions to ask the doctor. */
export function QuestionsCard({ caseId }: { caseId: string }) {
  const questions = useQuestions(caseId);
  if (questions.status === "loading") return <LoadingState rows={1} />;
  const all = questions.data ?? [];
  const first = all.filter((q) => q.priority === 1);
  const shown = (first.length ? first : all).slice(0, 3);
  return (
    <Card title="Questions worth asking" icon={Files} href={`/cases/${caseId}/questions`} hrefLabel="See all questions">
      {shown.length ? (
        <>
          <p className="text-sm text-muted-foreground">
            {plural(all.length, "question", "questions")}
            {first.length ? `, ${first.length} to start with` : ""}
          </p>
          <ul className="space-y-3">
            {shown.map((q) => <li key={q.id} className="border-l-2 border-primary/40 pl-4">{q.text}</li>)}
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
  if (so.status === "loading") return <LoadingState rows={1} />;
  const state = so.data?.status ?? "none";
  const rows = comparison.data?.rows ?? [];
  const differs = rows.filter((r) => r.relationship === "differs" || r.relationship === "changed" || r.relationship === "unresolved").length;
  return (
    <Card title="Second opinion" icon={Scale} href={`/cases/${caseId}/second-opinion`} hrefLabel={state === "ready" ? "See the comparison" : "Add a second opinion"}>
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
