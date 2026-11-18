"use client";

import Link from "next/link";
import { BookHeart } from "lucide-react";
import { EmptyState, ErrorState, LoadingState } from "@/components/medical/states";
import { RecordRequestList, recordRequestLines } from "@/components/shared/record-request-list";
import { buttonVariants } from "@/components/ui/button";
import type { Lang } from "@/domain/case-report";
import type { HealthBook } from "@/domain/types";
import { api } from "@/lib/api";
import { caseHref } from "@/lib/case-paths";
import { useQuery } from "@/lib/use-query";
import { bookDate, tb } from "@/i18n/health-book-text";
import { cn } from "@/lib/utils";
import { Spark } from "./spark";

function Section({ id, title, children }: { id: string; title: string; children: React.ReactNode }) {
  return (
    <section aria-labelledby={id} className="paper space-y-3 p-5">
      <h2 id={id} className="text-xl">{title}</h2>
      {children}
    </section>
  );
}

/** The year headings of the history: items arrive newest first, so the years come out newest first too. */
function byYear(items: HealthBook["history"]): [string, HealthBook["history"]][] {
  const years = new Map<string, HealthBook["history"]>();
  for (const item of items) {
    const year = item.date.slice(0, 4);
    years.set(year, [...(years.get(year) ?? []), item]);
  }
  return [...years.entries()];
}

/** What the book holds, once it is loaded. Results only: no source ids, nothing about how a review was made, no advice. */
export function HealthBookBody({ book, lang }: { book: HealthBook; lang: Lang }) {
  const t = (key: string, vars?: Record<string, string | number>) => tb(key, vars, lang);
  if (book.reportsUsed === 0) {
    return <EmptyState icon={BookHeart} title={t("book.empty.title")} body={t("book.empty.body")} action={{ label: t("book.empty.start"), href: "/home" }} />;
  }
  const hasVisit = book.toAsk.length > 0 || book.pendingTests.length > 0 || book.medicines.length > 0 || book.toCollect.length > 0;
  return (
    <div className="space-y-5" data-testid="health-book">
      <p className="text-sm text-muted-foreground">
        {book.reportsUsed === 1 || !book.since ? t("book.from.one") : t("book.from.many", { n: book.reportsUsed, date: bookDate(book.since, lang) })}
      </p>

      {hasVisit && (
        <Section id="book-visit" title={t("book.visit.title")}>
          {book.toCollect.length > 0 && (
            <div className="space-y-2">
              <h3 className="font-medium">{t("book.collect.title")}</h3>
              <RecordRequestList
                intro={t("book.collect.intro")}
                lines={recordRequestLines(book.toCollect.map((r) => ({ text: r.text, kind: r.kind })))}
                copyLabel={t("book.collect.copy")}
                copiedLabel={t("book.collect.copied")}
                shareLabel={t("book.collect.share")}
              />
            </div>
          )}
          {book.toAsk.length > 0 && (
            <div className="space-y-2">
              <h3 className="font-medium">{t("book.ask.title")}</h3>
              <ul className="divide-y rounded-2xl border">
                {book.toAsk.map((q) => (
                  <li key={q.caseId} className="flex flex-wrap items-center justify-between gap-3 p-3">
                    <span className="min-w-0">
                      <span className="block truncate font-medium">{q.title}</span>
                      <span className="block text-sm text-muted-foreground">{t("book.ask.line", { open: q.open, total: q.total })}</span>
                    </span>
                    <Link href={caseHref(q.caseId, "/questions")} className={cn(buttonVariants({ size: "sm", variant: "outline" }))}>
                      {t("book.ask.open")}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {book.pendingTests.length > 0 && (
            <div className="space-y-2">
              <h3 className="font-medium">{t("book.tests.title")}</h3>
              <ul className="list-disc space-y-1 pl-5">
                {book.pendingTests.map((test) => (
                  <li key={`${test.caseId}-${test.text}`}>{test.text}</li>
                ))}
              </ul>
            </div>
          )}
          {book.medicines.length > 0 && (
            <div className="space-y-2">
              <h3 className="font-medium">{t("book.meds.title")}</h3>
              <ul className="divide-y rounded-2xl border">
                {book.medicines.map((m) => (
                  <li key={`${m.caseId}-${m.name}`} className="p-3">
                    <span className="block font-medium">{m.name}</span>
                    <span className="block text-sm text-muted-foreground">
                      {[m.frequency, t("book.meds.seen", { date: bookDate(m.seenOn, lang) })].filter(Boolean).join(" · ")}
                    </span>
                  </li>
                ))}
              </ul>
              <p className="text-sm text-muted-foreground">{t("book.meds.note")}</p>
            </div>
          )}
        </Section>
      )}

      <Section id="book-trends" title={t("book.trends.title")}>
        {book.trends.length === 0 ? (
          <p className="text-muted-foreground">{t("book.trends.empty")}</p>
        ) : (
          <ul className="space-y-5">
            {book.trends.map((s) => (
              <li key={`${s.name}-${s.unit ?? ""}`} className="space-y-1">
                <p className="font-medium">
                  {s.name}
                  {s.unit ? <span className="text-muted-foreground"> ({s.unit})</span> : null}
                </p>
                <Spark series={s} />
                {s.range?.low !== undefined && s.range?.high !== undefined && (
                  <p className="text-sm text-muted-foreground">{t("book.trends.range", { low: s.range.low, high: s.range.high })}</p>
                )}
                <p>{s.summary}</p>
              </li>
            ))}
          </ul>
        )}
      </Section>

      {book.history.length > 0 && (
        <Section id="book-history" title={t("book.history.title")}>
          {byYear(book.history).map(([year, items]) => (
            <div key={year} className="space-y-2">
              <h3 className="text-sm font-bold text-muted-foreground">{year}</h3>
              <ol className="space-y-2 border-l pl-4">
                {items.map((item) => (
                  <li key={`${item.date}-${item.label}`}>
                    <span className="block text-sm text-muted-foreground">
                      {bookDate(item.date, lang)} · {t(`book.kind.${item.kind}`)}
                    </span>
                    <Link href={caseHref(item.caseId)} className="underline-offset-4 hover:underline">{item.label}</Link>
                  </li>
                ))}
              </ol>
            </div>
          ))}
        </Section>
      )}

      <p className="text-sm text-muted-foreground">{t("book.note")}</p>
    </div>
  );
}

/** One person's Health Book, loaded in the screen language. */
export function HealthBookView({ personId, lang }: { personId: string; lang: Lang }) {
  const book = useQuery(`health-book:${personId}:${lang}`, () => api.getHealthBook(personId, lang));
  if (book.status === "error" && !book.data) {
    return <ErrorState title={tb("book.failed", {}, lang)} body="" onRetry={book.reload} />;
  }
  if (!book.data) return <LoadingState label={tb("book.loading", {}, lang)} rows={3} />;
  return <HealthBookBody book={book.data} lang={lang} />;
}
