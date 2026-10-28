"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { CreditCard, Settings, SquarePen } from "lucide-react";
import { caseTitle } from "@/components/case/case-row";
import { LoadingState } from "@/components/medical/states";
import type { CaseSummary } from "@/domain/types";
import { useCases } from "@/features/case/hooks";
import { openBuyCredits, useCredits } from "@/features/credits/hooks";
import { usePeople } from "@/features/family/hooks";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { creditsLabel } from "@/i18n/credits-text";
import { tf } from "@/i18n/family-text";
import { groupByDay } from "@/lib/app/ui-logic";
import { readSeen, SEEN_EVENT } from "@/lib/app/seen";
import { cn } from "@/lib/utils";
import { Logo } from "./logo";
import { caseHref, useCurrentCaseId } from "@/lib/case-routes";

const item =
  "flex min-h-12 w-full items-center gap-3 rounded-xl px-3 text-base font-medium transition-colors hover:bg-card-raised focus-visible:outline-2 focus-visible:outline-ring";

/**
 * The cases pane (the drawer on a phone): a new case, cases by date each tagged with the person they are for, and at the
 * bottom credits and Settings. `onNavigate` lets the drawer close after a choice.
 */
export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const currentCase = useCurrentCaseId();
  const cases = useCases();
  const credits = useCredits();
  const people = usePeople();
  const lang = useUiLang();
  const [seen, setSeen] = useState<Set<string>>(new Set());
  const balance = credits.data?.balance;
  // A tag on every case is only useful once the account looks after more than one person.
  const showTags = (people.data?.people.length ?? 0) > 1;

  useEffect(() => {
    const read = () => setSeen(readSeen());
    read();
    window.addEventListener(SEEN_EVENT, read);
    return () => window.removeEventListener(SEEN_EVENT, read);
  }, []);

  const groups = groupByDay(cases.data ?? [], new Date());

  const row = (c: CaseSummary) => {
    const here = currentCase === c.id;
    const reviewing = c.status === "processing";
    const fresh = (c.status === "complete" || c.status === "partial") && !seen.has(c.id) && !here;
    const tag = showTags && c.personName ? (c.personRelation === "self" ? tf("family.me", {}, lang) : c.personName) : null;
    return (
      <li key={c.id}>
        <Link
          href={caseHref(c.id)}
          onClick={onNavigate}
          aria-current={here ? "page" : undefined}
          data-state={here ? "selected" : reviewing ? "reviewing" : fresh ? "new" : "idle"}
          className={cn(
            "flex min-h-12 items-center gap-2 rounded-xl px-3 py-1.5 text-base text-foreground transition-colors hover:bg-card-raised focus-visible:outline-2 focus-visible:outline-ring",
            here && "bg-card font-medium shadow-[inset_3px_0_0_var(--accent-brand)]",
          )}
        >
          <span className="min-w-0 flex-1">
            <span className="block truncate">{caseTitle(c)}</span>
            {tag && <span className="block truncate text-sm text-muted-foreground">{tag}</span>}
          </span>
          {reviewing && (
            <span role="img" aria-label={ta("nav.reviewing", {}, lang)} className="size-2.5 shrink-0 animate-pulse rounded-full bg-star motion-reduce:animate-none" />
          )}
          {fresh && <span role="img" aria-label={ta("nav.newResult", {}, lang)} className="size-2.5 shrink-0 rounded-full bg-primary" />}
        </Link>
      </li>
    );
  };

  const group = (key: string, list: CaseSummary[]) =>
    list.length > 0 && (
      <section aria-label={ta(key, {}, lang)} className="space-y-0.5">
        <h2 className="px-3 pb-1 pt-3 text-sm font-medium text-muted-foreground">{ta(key, {}, lang)}</h2>
        <ul className="space-y-0.5">{list.map(row)}</ul>
      </section>
    );

  return (
    <div className="flex h-full min-h-0 flex-col gap-3 p-3">
      <div className="flex items-center justify-between px-1 pt-1">
        <Logo href="/home" />
      </div>

      <Link href="/home" onClick={onNavigate} className={cn(item, "border bg-card text-foreground")} data-testid="new-case">
        <SquarePen aria-hidden className="size-5" /> {ta("nav.newCase", {}, lang)}
      </Link>

      <nav aria-label={ta("nav.cases", {}, lang)} className="min-h-0 flex-1 overflow-y-auto">
        {cases.status === "loading" && !cases.data && <LoadingState rows={2} />}
        {group("nav.today", groups.today)}
        {group("nav.earlier", groups.earlier)}
        {cases.status === "success" && (cases.data?.length ?? 0) === 0 && (
          <p className="px-3 py-2 text-base text-muted-foreground">{ta("nav.noCases", {}, lang)}</p>
        )}
      </nav>

      <div className="space-y-1 border-t pt-3">
        <button type="button" onClick={() => { openBuyCredits(); onNavigate?.(); }} className={cn(item, "justify-between")} data-testid="credits-button">
          <span className="flex items-center gap-3">
            <CreditCard aria-hidden className="size-5" />
            <span>
              {balance === undefined ? "" : creditsLabel(balance, lang)}
            </span>
          </span>
          <span className="text-base font-medium text-primary">{ta("credits.add", {}, lang)}</span>
        </button>
        <Link
          href="/profile"
          onClick={onNavigate}
          aria-current={pathname === "/profile" ? "page" : undefined}
          className={cn(item, pathname === "/profile" && "bg-card")}
        >
          <Settings aria-hidden className="size-5" /> {ta("nav.settings", {}, lang)}
        </Link>
      </div>
    </div>
  );
}
