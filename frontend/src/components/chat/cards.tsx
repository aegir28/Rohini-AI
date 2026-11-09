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
  useCase,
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
import { t } from "@/i18n";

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
      <p>{t("cards.loadFailed")}</p>
      <button
        type="button"
        onClick={query.reload}
        className="inline-flex items-center gap-1 rounded-lg border bg-card px-3 py-1.5 text-sm font-medium hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring"
      >
        {t("common.retry")}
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
  const partial = useCase(caseId).data?.status === "partial";
  if (report.status !== "success") return <CardState query={report} title={t("cards.found")} rows={2} />;
  const section = (n: number) => report.data?.sections.find((s) => s.number === n)?.items.filter((i) => i.kind !== "template") ?? [];
  const yourCase = section(1);
  const found = section(2);
  const unclear = [...section(9), ...section(10)];
  return (
    <div className="space-y-4">
      {yourCase.length > 0 && (
        <Card title={t("cards.yourCase")} icon={FileText}>
          <ul className="space-y-3">{yourCase.slice(0, 2).map((i) => <Sentence key={i.id} item={i} />)}</ul>
        </Card>
      )}
      <Card
        title={t("cards.found")}
        icon={BookOpenCheck}
        href={caseHref(caseId, "/analysis")}
        hrefLabel={t("cards.seeFull")}
      >
        {found.length ? (
          <>
            <p className="text-sm text-muted-foreground">{plural(found.length, "important finding", "important findings")}</p>
            <ul className="space-y-4">{found.slice(0, 3).map((i) => <Sentence key={i.id} item={i} />)}</ul>
          </>
        ) : <p className="text-muted-foreground" data-testid={partial ? "found-incomplete" : undefined}>{t(partial ? "cards.incomplete" : "cards.nothingStood")}</p>}
      </Card>
      {unclear.length > 0 && (
        <Card title={t("cards.unclear")} icon={Scale}>
          <p className="text-sm text-muted-foreground">{unclear.length === 1 ? t("cards.unclearOne") : t("cards.unclearMany", { n: unclear.length })}</p>
          <ul className="space-y-4">{unclear.slice(0, 3).map((i) => <Sentence key={i.id} item={i} />)}</ul>
        </Card>
      )}
    </div>
  );
}

/** How much of what was said is backed by the records and by references. */
export function EvidenceCard({ caseId }: { caseId: string }) {
  const evidence = useEvidence(caseId);
  if (evidence.status !== "success") return <CardState query={evidence} title={t("cards.evidence")} />;
  const claims = (evidence.data?.claims ?? []).filter((c) => !c.removed);
  const supported = claims.filter((c) => c.status === "supported" || c.status === "partially_supported");
  const removed = (evidence.data?.claims ?? []).filter((c) => c.removed).length;
  return (
    <Card title={t("cards.evidence")} icon={BookOpenCheck} href={caseHref(caseId, "/analysis/evidence")} hrefLabel={t("cards.seeSources")}>
      {claims.length ? (
        <>
          <p>
            {claims.length === 1 ? t("cards.checkedOne") : t("cards.checkedMany", { n: claims.length })}{" "}
            {t("cards.supportedN", { n: supported.length })}
            {removed ? ` ${t("cards.removedN", { n: removed })}` : ""}
          </p>
          <p className="text-sm text-muted-foreground">
            {t("cards.srcA")} <span className="font-medium">{t("cards.srcWord")}</span> {t("cards.srcB")}
          </p>
        </>
      ) : <p className="text-muted-foreground">{t("cards.noOutside")}</p>}
    </Card>
  );
}

/** The full report. */
export function ReportCard({ caseId }: { caseId: string }) {
  return (
    <Card title={t("cards.yourReport")} icon={FileText}>
      <p>{t("cards.reportBody")}</p>
      <Link href={caseHref(caseId, "/report")} className={cn(buttonVariants({ size: "lg" }), "rounded-2xl")}>
        {t("cards.readReport")} <ArrowRight aria-hidden data-icon="inline-end" />
      </Link>
    </Card>
  );
}

/** The personalised questions to ask the doctor. */
export function QuestionsCard({ caseId }: { caseId: string }) {
  const questions = useQuestions(caseId);
  if (questions.status !== "success") return <CardState query={questions} title={t("cards.questions")} />;
  const all = questions.data ?? [];
  const first = all.filter((q) => q.priority === 1);
  const shown = (first.length ? first : all).slice(0, 3);
  return (
    <Card title={t("cards.questions")} icon={Files} href={caseHref(caseId, "/questions")} hrefLabel={t("cards.seeQ")}>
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
      ) : <p className="text-muted-foreground">{t("cards.noQuestions")}</p>}
    </Card>
  );
}

/** Another doctor's opinion, compared with the first. */
export function SecondOpinionCard({ caseId }: { caseId: string }) {
  const so = useSecondOpinion(caseId);
  const comparison = useComparison(caseId);
  if (so.status !== "success") return <CardState query={so} title={t("tab.secondOpinion")} />;
  const state = so.data?.status ?? "none";
  const rows = comparison.data?.rows ?? [];
  const differs = rows.filter((r) => r.relationship === "differs" || r.relationship === "changed" || r.relationship === "unresolved").length;
  return (
    <Card title={t("tab.secondOpinion")} icon={Scale} href={caseHref(caseId, "/second-opinion")} hrefLabel={state === "ready" ? t("cards.seeCmp") : t("reportpage.addSo")}>
      {state === "none" && <p>{t("cards.soBody")}</p>}
      {state === "processing" && <p role="status">{t("cards.soComparing")}</p>}
      {state === "ready" && (
        <p>
          {so.data?.documentName ? t("cards.cmpDoc", { name: so.data.documentName }) : t("cards.cmpSecond")}{" "}
          {rows.length ? (rows.length === 1 ? t("cards.topicsOne", { d: differs }) : t("cards.topicsMany", { n: rows.length, d: differs })) : t("cards.noTopics")}
        </p>
      )}
    </Card>
  );
}

/** The specialist viewpoints that were consulted, and how many findings each raised. */
export function SpecialistsCard({ caseId }: { caseId: string }) {
  const perspectives = usePerspectives(caseId);
  if (perspectives.status !== "success") return <CardState query={perspectives} title={t("cards.viewpoints")} />;
  const reports = perspectives.data?.reports ?? [];
  const incomplete = reports.filter((r) => r.status !== "complete").length;
  return (
    <Card title={t("cards.viewpoints")} icon={Files} href={caseHref(caseId, "/analysis/perspectives")} hrefLabel={t("cards.readViewpoints")}>
      {reports.length ? (
        <>
          <p>
            {reports.length === 1 ? t("cards.lookedOne") : t("cards.lookedMany", { n: reports.length })}
          </p>
          <ul className="space-y-1">
            {/* A viewpoint that could not be completed is listed first and marked, so it is never lost behind the others. */}
            {[...reports.filter((r) => r.status !== "complete"), ...reports.filter((r) => r.status === "complete")].slice(0, 5).map((r) => (
              <li key={r.id} className="flex flex-wrap items-baseline gap-x-2">
                <span className="font-medium">{r.name}</span>
                {r.status !== "complete" ? (
                  <FlagMarker flag="uncertain" label={t("cards.incompleteLabel")} />
                ) : (
                  <span className="text-sm text-muted-foreground">{plural(r.findings.length, "finding", "findings")}</span>
                )}
              </li>
            ))}
          </ul>
          {incomplete > 0 && (
            <p className="text-sm text-muted-foreground">
              {incomplete === 1 ? t("cards.incompleteOne") : t("cards.incompleteMany", { n: incomplete })}
            </p>
          )}
        </>
      ) : <p className="text-muted-foreground">{t("cards.noViewpoints")}</p>}
    </Card>
  );
}

/** The reviewer's overall read: where the viewpoints agree, differ or leave something open. */
export function ReviewerCard({ caseId }: { caseId: string }) {
  const synthesis = useSynthesis(caseId);
  const cross = useCrossReview(caseId);
  if (synthesis.status !== "success") return <CardState query={synthesis} title={t("cards.together")} />;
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
    <Card title={t("cards.together")} icon={Scale} href={caseHref(caseId, "/analysis/summary")} hrefLabel={t("cards.seeSummary")}>
      {items.length ? (
        <>
          <p>
            {t("cards.togetherBody")}
          </p>
          <p className="text-sm text-muted-foreground">
            {parts.length ? `${parts.join("; ")}.` : t("cards.noClear")}
          </p>
        </>
      ) : <p className="text-muted-foreground">{t("cards.nothingTogether")}</p>}
    </Card>
  );
}
