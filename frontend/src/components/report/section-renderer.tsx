import type { FC } from "react";
import Link from "next/link";
import type { ReportItem, ReportSection, ReportSectionType } from "@/domain/types";
import { tk } from "@/i18n";
import { cn } from "@/lib/utils";
import { SecondOpinionBrief } from "@/components/medical/second-opinion-brief";
import { EvidenceChip } from "@/components/medical/evidence-chip";
import { FlagMarker, KindTag, flagSurface } from "@/components/medical/markers";
import {
  ImageCrosscheckCard,
  ImageFailedNote,
  ImageGroupCard,
  ImageIdChip,
  ImageLimitsNote,
  ImageText,
  ImagesSummaryLine,
} from "@/components/medical/image-evidence";
import { groupImageBlocks, imageIdsIn, imageRole } from "@/lib/image-evidence";

/**
 * Renders any report section from JSON. The report layout is data-driven:
 * a new section type needs one renderer here and no new page. Unknown types
 * fall back to a plain list, so the page never breaks on new backend output.
 *
 * Rule: every sentence carries an item ID and a "Source" chip. Only fixed
 * template text (disclaimers, "nothing found" notes) is untraced.
 */

/** Items that come from an uploaded photo or scan get their own look (see components/medical/image-evidence). */
function renderImageItem(item: ReportItem) {
  switch (imageRole(item)) {
    case "image_crosscheck":
      return <ImageCrosscheckCard item={item} />;
    case "image_failed":
      return <ImageFailedNote item={item} />;
    case "image_limits":
      return <ImageLimitsNote item={item} />;
    case "images":
      return <ImagesSummaryLine item={item} />;
    default:
      return null;
  }
}

function Sentence({ item }: { item: ReportItem }) {
  if (item.kind === "template") {
    return <p className="leading-relaxed text-muted-foreground">{item.text}</p>;
  }
  const image = renderImageItem(item);
  if (image) return image;
  return (
    <div className={cn("space-y-1.5", item.flag && cn("rounded-2xl border p-4", flagSurface[item.flag]))}>
      <p className="text-[1.05rem] leading-relaxed">
        <ImageText text={item.text} />
        {item.id && <span className="print-only ml-1 text-xs text-muted-foreground">[{item.id}]</span>}
      </p>
      <div className="flex flex-wrap items-center gap-2">
        <KindTag kind={item.kind} plain />
        {item.flag && <FlagMarker flag={item.flag} />}
        {item.evidenceIds.map((id) => <EvidenceChip key={id} itemId={id} describes={item.text} />)}
      </div>
    </div>
  );
}

const ListSection: FC<{ section: ReportSection }> = ({ section }) => (
  <ul className="space-y-5">
    {groupImageBlocks(section.items).map((b, i) =>
      b.type === "image" ? (
        <li key={`img-${b.imageId}`}><ImageGroupCard imageId={b.imageId} summary={b.summary} observations={b.observations} /></li>
      ) : (
        <li key={b.item.id ?? i}><Sentence item={b.item} /></li>
      ),
    )}
  </ul>
);

/** One labelled line of a card. Nothing is shown for a field the report did not fill. */
const Field: FC<{ label: string; value?: string; tone?: "muted" | "warn" }> = ({ label, value, tone }) =>
  value ? (
    <p className={cn("text-sm leading-relaxed", tone === "warn" && "text-amber-900")}>
      <span className="font-medium">{label}: </span>
      <span className={cn(tone !== "warn" && "text-muted-foreground")}>{value}</span>
    </p>
  ) : null;

const Sources: FC<{ item: ReportItem }> = ({ item }) => (
  <div className="flex flex-wrap items-center gap-2">
    {item.flag && <FlagMarker flag={item.flag} />}
    {item.evidenceIds.map((id) => <EvidenceChip key={id} itemId={id} describes={item.text} />)}
  </div>
);

const MedicinesSection: FC<{ section: ReportSection }> = ({ section }) => (
  <div className="space-y-4">
    <ul className="space-y-4">
      {section.items.map((m, i) =>
        m.kind === "template" || !m.meta?.medicine ? (
          // Template lines, and notes such as "the prescription could not be read", are plain sentences, never a medicine card.
          <li key={i}><Sentence item={m} /></li>
        ) : (
          <li key={m.id} className="space-y-2 rounded-2xl border p-4" data-testid="medicine-card">
            <p className="font-heading text-lg">{m.text.replace(/\.$/, "")}</p>
            <div className="grid gap-x-6 gap-y-1 sm:grid-cols-2">
              <Field label="Dose" value={m.meta?.dose} />
              <Field label="How often" value={m.meta?.frequency} />
              <Field label="How long" value={m.meta?.duration} />
              <Field label="Documented reason" value={m.meta?.reason} tone={m.meta?.reason_documented === "no" ? "warn" : undefined} />
            </div>
            <Field label="Response so far" value={m.meta?.response} tone={m.meta?.response_code === "safety_concern" ? "warn" : undefined} />
            <Field label="What this is based on" value={m.meta?.response_basis} />
            <Field label="Limit" value={m.meta?.response_limit} tone="warn" />
            <Field label="Related results" value={m.meta?.related_results} />
            <Field label="Missing" value={m.meta?.missing} tone="warn" />
            <Field label="Points raised by the reviews" value={m.meta?.points_raised} />
            <Field label="Note" value={m.meta?.note} />
            {m.meta?.quote && <p className="text-xs italic text-muted-foreground">Your record says: “{m.meta.quote}”</p>}
            <Sources item={m} />
          </li>
        ),
      )}
    </ul>
    <p className="text-sm text-muted-foreground">This is only what your records list. Please don’t start, stop or change any medicine on your own. Your prescriber decides.</p>
  </div>
);

const TestsSection: FC<{ section: ReportSection }> = ({ section }) => (
  <ul className="space-y-4">
    {section.items.map((t, i) =>
      t.kind === "template" || !t.meta?.test ? (
        <li key={t.id ?? i}><Sentence item={t} /></li>
      ) : (
        <li key={t.id} className="space-y-1.5 rounded-2xl border p-4" data-testid="test-card">
          <p className="font-heading text-lg">{t.text.replace(/\.$/, "")}</p>
          <Field label="Why it is done" value={t.meta?.why} />
          <Field label="How it relates to your treatment" value={t.meta?.relation} />
          <Field label="Date" value={t.meta?.date} />
          <Field label="Marked in the document" value={t.meta?.marked} tone="warn" />
          <Sources item={t} />
        </li>
      ),
    )}
  </ul>
);

const MissingSection: FC<{ section: ReportSection }> = ({ section }) => (
  <ul className="space-y-4">
    {section.items.map((g, i) =>
      g.kind === "template" ? (
        <li key={i}><Sentence item={g} /></li>
      ) : (
        <li key={g.id} className={cn("space-y-1.5 rounded-2xl border p-4", flagSurface.missing)} data-testid="missing-card">
          {imageRole(g) === "image_gap" && (
            <p className="flex items-center gap-2 text-xs font-medium text-photo">
              {imageIdsIn(g.text)[0] && <ImageIdChip id={imageIdsIn(g.text)[0]} />} About a photo you uploaded
            </p>
          )}
          <p className="font-medium"><ImageText text={g.text} /></p>
          <Field label="Why it matters" value={g.meta?.why} />
          <Field label="What it could affect" value={g.meta?.decision} />
          <Field label="Ask your doctor" value={g.meta?.question} />
          <Field label="Raised by" value={g.meta?.raised_by} />
          <Sources item={g} />
        </li>
      ),
    )}
  </ul>
);

const SpecialistsSection: FC<{ section: ReportSection }> = ({ section }) => (
  <div className="space-y-4">
    <p className="text-muted-foreground">Several medical perspectives looked at your case separately. We show what they found and how many finished, not a paragraph for each one.</p>
    <ul className="space-y-4">
      {section.items.map((it, i) => (
        <li key={it.id ?? i} className="space-y-1">
          <Sentence item={it} />
          <Field label="Raised by" value={it.meta?.by} />
          {it.meta?.names && (
            <details className="text-sm">
              <summary className="cursor-pointer text-primary">Which perspectives</summary>
              <p className="mt-1 text-muted-foreground">{it.meta.names}</p>
            </details>
          )}
        </li>
      ))}
    </ul>
  </div>
);

const PRIORITY_LABEL: Record<string, string> = { high: "High", medium: "Medium", low: "Low" };

const PrioritiesSection: FC<{ section: ReportSection }> = ({ section }) => (
  <div className="space-y-6">
    {(["high", "medium", "low"] as const).map((level) => {
      const items = section.items.filter((i) => i.meta?.priority === level);
      if (!items.length) return null;
      return (
        <div key={level} className="space-y-3">
          <h4 className="font-heading text-lg">{PRIORITY_LABEL[level]} priority</h4>
          <ul className="space-y-4">
            {items.map((it) => (
              <li key={it.id} className="space-y-1">
                <Sentence item={it} />
                <Field label="Why" value={it.meta?.why} />
              </li>
            ))}
          </ul>
        </div>
      );
    })}
    {section.items.filter((i) => !i.meta?.priority).map((it, i) => <Sentence key={it.id ?? i} item={it} />)}
  </div>
);

const QuestionsSection: FC<{ section: ReportSection }> = ({ section }) => {
  const brief = section.items.find((i) => i.meta?.role === "second_opinion_brief");
  const questions = section.items.filter((i) => i.meta?.role !== "second_opinion_brief");
  return (
    <div className="space-y-5">
      {brief && <SecondOpinionBrief item={brief} />}
      <ol className="space-y-5">
        {questions.map((q, i) => (
          <li key={q.id ?? i} className="flex gap-4">
            <span aria-hidden className="grid size-7 shrink-0 place-items-center rounded-full bg-secondary font-heading text-sm text-secondary-foreground">{i + 1}</span>
            <div className="min-w-0 flex-1 space-y-1.5">
              <p className="text-[1.05rem] leading-snug"><ImageText text={q.text} /></p>
              <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <span>{q.meta?.category}</span>
                {q.evidenceIds.slice(0, 1).map((id) => <EvidenceChip key={id} itemId={id} label="Evidence" describes={q.text} />)}
              </div>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
};

const ReferencesSection: FC<{ section: ReportSection }> = ({ section }) => (
  <ul className="space-y-4">
    {section.items.map((r) => (
      <li key={r.id} className="flex flex-wrap items-start justify-between gap-3 text-sm">
        <p className="min-w-0 flex-1 basis-60">{r.text}</p>
        {r.evidenceIds.map((id) => <EvidenceChip key={id} itemId={id} describes={r.text} />)}
      </li>
    ))}
    <li className="text-xs text-muted-foreground">Note: the reference summaries here are synthetic placeholders, not real guidelines.</li>
  </ul>
);

const DisclaimerSection: FC<{ section: ReportSection }> = ({ section }) => (
  <div className="space-y-3 rounded-2xl bg-secondary/60 p-5">
    {section.items.map((it, i) => {
      // What a photo cannot show, and a photo that could not be analysed, keep their photo treatment here too.
      const image = renderImageItem(it);
      return image ? <div key={it.id ?? i}>{image}</div> : <p key={it.id ?? i} className="leading-relaxed"><ImageText text={it.text} /></p>;
    })}
    <p className="text-sm text-muted-foreground">If you have urgent symptoms, call 112 or 108, or go to the nearest emergency department.</p>
  </div>
);

const RENDERERS: Record<ReportSectionType, FC<{ section: ReportSection }>> = {
  bullets: ListSection,
  medicines: MedicinesSection,
  tests: TestsSection,
  missing: MissingSection,
  specialists: SpecialistsSection,
  priorities: PrioritiesSection,
  questions: QuestionsSection,
  references: ReferencesSection,
  disclaimer: DisclaimerSection,
};

/**
 * `heading`: "none" when the section is the only one in its group (the group
 * title is the heading), "sub" for a quiet sub-heading, "full" for a numbered one.
 */
export function SectionRenderer({ section, caseId, heading = "full" }: { section: ReportSection; caseId: string; heading?: "none" | "sub" | "full" }) {
  // Unknown section types (e.g. from a newer backend) degrade to a plain list.
  const Renderer = RENDERERS[section.type] ?? ListSection;
  const titleId = `report-s${section.number}`;
  return (
    <section id={`s${section.number}`} aria-labelledby={heading === "none" ? undefined : titleId} className="report-section scroll-mt-28 space-y-4">
      {heading === "full" && (
        <header className="flex items-baseline gap-3 border-b pb-2">
          <span aria-hidden className="font-heading text-2xl text-muted-foreground/60">{section.number}</span>
          <h2 id={titleId} className="text-2xl">{tk(`report.s${section.number}`)}</h2>
        </header>
      )}
      {heading === "sub" && <h3 id={titleId} className="font-heading text-xl text-ink">{tk(`report.s${section.number}`)}</h3>}
      <Renderer section={section} />
      {section.type === "questions" && (
        <Link href={`/cases/${caseId}/questions`} data-no-print className="no-print inline-block text-sm font-medium text-primary underline underline-offset-4">
          Open the question tracker
        </Link>
      )}
    </section>
  );
}
