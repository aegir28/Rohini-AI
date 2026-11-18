"use client";

import { useEffect, useState } from "react";
import { HealthBookView } from "@/components/health-book/health-book";
import { personLabel } from "@/components/family/person-chips";
import { PageHeader } from "@/components/layout/page-header";
import { LoadingState } from "@/components/medical/states";
import { usePeople } from "@/features/family/hooks";
import { useUiLang } from "@/features/family/language";
import { tb } from "@/i18n/health-book-text";
import { cn } from "@/lib/utils";

/**
 * /health-book: one person's reports put together. The person is chosen with the chips; a link from elsewhere can name
 * one with `?person=<id>` (read from the address once, on the device, so the page works the same in the packed app).
 */
export default function HealthBookPage() {
  const lang = useUiLang();
  const people = usePeople();
  const [chosen, setChosen] = useState<string | null>(null);

  useEffect(() => {
    const wanted = new URLSearchParams(window.location.search).get("person");
    if (wanted) setChosen(wanted);
  }, []);

  const list = people.data?.people ?? [];
  const person = list.find((p) => p.id === chosen) ?? list.find((p) => p.isSelf) ?? list[0];

  return (
    <>
      <PageHeader title={tb("book.title", {}, lang)} description={tb("book.intro", {}, lang)} />
      {list.length > 1 && (
        <div role="radiogroup" aria-label={tb("book.who", {}, lang)} className="mb-5 flex flex-wrap gap-2" data-testid="book-people">
          {list.map((p) => (
            <button
              key={p.id}
              type="button"
              role="radio"
              aria-checked={person?.id === p.id}
              onClick={() => setChosen(p.id)}
              className={cn(
                "min-h-12 rounded-full border px-5 py-2 text-base transition-colors focus-visible:outline-2 focus-visible:outline-ring",
                person?.id === p.id ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-secondary",
              )}
            >
              {personLabel(p, lang)}
            </button>
          ))}
        </div>
      )}
      {person ? <HealthBookView key={person.id} personId={person.id} lang={lang} /> : <LoadingState rows={2} />}
    </>
  );
}
