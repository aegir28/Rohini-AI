import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { HistoryBack } from "@/components/layout/history-back";
import { PUBLIC_PAGES, pageBySlug } from "@/content/public-pages";

export const dynamicParams = false;

export function generateStaticParams() {
  return PUBLIC_PAGES.map((p) => ({ page: p.slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ page: string }> }): Promise<Metadata> {
  const page = pageBySlug((await params).page);
  return page ? { title: page.title, description: page.summary } : {};
}

export default async function InfoPage({ params }: { params: Promise<{ page: string }> }) {
  const page = pageBySlug((await params).page);
  if (!page) notFound();
  return (
    <article className="mx-auto max-w-3xl space-y-8 px-5 py-14 sm:px-6">
      <HistoryBack />
      <header className="space-y-2">
        <h1 className="text-4xl">{page.title}</h1>
        <p className="text-lg text-muted-foreground">{page.summary}</p>
      </header>
      {page.sections.map((s) => (
        <section key={s.heading} className="space-y-3">
          <h2 className="text-2xl">{s.heading}</h2>
          {s.paragraphs.map((p) => (
            <p key={p} className="text-base leading-relaxed">
              {p}
            </p>
          ))}
        </section>
      ))}
    </article>
  );
}
