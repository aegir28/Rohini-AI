"use client";

import { useState } from "react";
import { Copy, HelpCircle } from "lucide-react";
import type { CaseItem } from "@/domain/case-report";
import { pick, untranslated } from "@/domain/case-report";
import { cn } from "@/lib/utils";
import { label, useCaseReportCtx } from "./context";
import { BadgePill, EvidenceChips } from "./evidence";

const EXPLAIN: Record<string, string> = {
  R01: "Two dates in the records cannot both be right for the same event. This does not say which date is wrong; it is a point to ask a clinician about.",
  R02: "Nothing on these documents shows that they belong to the same person. Ask the clinic to confirm, or bring documents that carry your full name.",
  R03: "A report and the picture should list the same views. When the counts differ, they may not be the same study.",
  R04: "When a report and an image are dated days apart, they may be two different studies.",
  R05: "A test that was advised but has no result in the records may not have been done, or its result may simply be missing from what was uploaded.",
  R06: "Without the prescription, the medicine names, doses and directions cannot be checked.",
  R07: "This is how the image appears to an AI, not a diagnosis. A clinician needs to look at the image itself.",
  R08: "Records that name both sides may be describing different sides, or one of them may be a slip. Ask which side is meant.",
  R09: "A value that no person can have is usually a typing or unit mistake in the document. It has not been changed here.",
  R10: "Many conditions are usually followed up in a certain way. This is a question to ask, not a statement that something was missed.",
  R11: "These marks say how the document looks. They are not a judgement about the document.",
  R12: "Two results for the same test on the same day should match. Ask which one is correct.",
};

/** A short, plain explanation the person can open next to a finding. It never says a document or a doctor is wrong. */
export function ExplainThis({ rule, why }: { rule?: string; why?: string }) {
  const [open, setOpen] = useState(false);
  const text = why || (rule ? EXPLAIN[rule] : undefined);
  if (!text) return null;
  return (
    <span className="mt-1 block">
      <button type="button" aria-expanded={open} onClick={() => setOpen((v) => !v)} className="inline-flex items-center gap-1 text-xs font-medium text-primary underline-offset-4 hover:underline">
        <HelpCircle aria-hidden className="size-3.5" /> Explain this
      </button>
      {open && <span className="mt-1 block rounded-md bg-muted/50 p-2 text-xs">{text}</span>}
    </span>
  );
}

export function Line({ item, children }: { item: CaseItem; children?: React.ReactNode }) {
  const { lang, level } = useCaseReportCtx();
  const note = untranslated(item.text, lang);
  return (
    <li className="space-y-1">
      <p className="text-sm leading-relaxed">
        {pick(item.text, lang, level)} <BadgePill badge={item.badge} />
        {note && <span className="ml-1 text-xs text-muted-foreground">(English)</span>}
      </p>
      {children}
      <EvidenceChips ids={item.evidence as string[]} />
    </li>
  );
}

export function Section({ id, title, children, className }: { id: string; title: string; children: React.ReactNode; className?: string }) {
  return (
    <section id={`sec-${id}`} aria-labelledby={`h-${id}`} className={cn("space-y-3", className)} data-testid={`section-${id}`}>
      <h2 id={`h-${id}`} className="font-heading text-xl text-ink">{title}</h2>
      {children}
    </section>
  );
}

export function ItemList({ items, empty }: { items: CaseItem[]; empty?: string }) {
  if (!items.length) return empty ? <p className="text-sm text-muted-foreground">{empty}</p> : null;
  return (
    <ul className="space-y-3">
      {items.map((it, i) => (
        <Line key={i} item={it}>
          <ExplainThis rule={typeof it.rule === "string" ? it.rule : undefined} why={typeof it.why === "string" ? it.why : undefined} />
        </Line>
      ))}
    </ul>
  );
}

/** Questions for one doctor, with a button that copies them as plain text. */
export function QuestionList({ title, questions, opener }: { title: string; questions: { id: string; text: string; evidence: string[] }[]; opener?: string }) {
  const [copied, setCopied] = useState(false);
  if (!questions.length) return null;
  const text = [opener, ...questions.map((q, i) => `${i + 1}. ${q.text}`)].filter(Boolean).join("\n");
  return (
    <div className="rounded-xl border bg-card p-4">
      <div className="mb-2 flex items-center justify-between gap-2">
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
          className="inline-flex min-h-9 items-center gap-1 rounded-md border px-2.5 text-xs font-medium hover:bg-muted"
        >
          <Copy aria-hidden className="size-3.5" /> {copied ? "Copied" : "Copy"}
        </button>
      </div>
      {opener && <p className="mb-2 rounded-md bg-muted/50 p-2 text-sm italic">{opener}</p>}
      <ol className="list-decimal space-y-3 pl-5 text-sm">
        {questions.map((q) => (
          <li key={q.id}>
            {q.text}
            <EvidenceChips ids={q.evidence} max={2} />
          </li>
        ))}
      </ol>
    </div>
  );
}

export function SectionTitle(key: string, report: Parameters<typeof label>[0], lang: Parameters<typeof label>[2]): string {
  return label(report, key, lang);
}
