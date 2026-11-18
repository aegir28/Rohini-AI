"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { BookHeart, Building2, FolderClosed, MapPin, Package, Settings, SquarePen } from "lucide-react";
import { caseTitle } from "@/components/case/case-row";
import { LoadingState } from "@/components/medical/states";
import type { CaseSummary } from "@/domain/types";
import { useCases } from "@/features/case/hooks";
import { useMyClinics } from "@/features/clinic/hooks";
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
import { Avatar } from "./avatar";
import { ThemeFlip } from "./theme-switch";
import { useAuth } from "@/features/auth/auth-context";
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
  const clinics = useMyClinics();
  const people = usePeople();
  const lang = useUiLang();
  const { user } = useAuth();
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
            <span className="flex items-center gap-2 truncate font-medium">
              <FolderClosed aria-hidden className="size-4 shrink-0 text-primary" />
              <span className="truncate">{caseTitle(c)}</span>
            </span>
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
            <Package aria-hidden className="size-5" />
            <span>{ta("credits.add", {}, lang)}</span>
          </span>
          {balance !== undefined && (
            <span className="min-w-0 truncate rounded-full bg-primary px-3 py-0.5 text-sm font-bold text-primary-foreground">{creditsLabel(balance, lang)}</span>
          )}
        </button>
        <Link
          href="/health-book"
          onClick={onNavigate}
          aria-current={pathname === "/health-book" ? "page" : undefined}
          className={cn(item, pathname === "/health-book" && "bg-card")}
          data-testid="health-book-link"
        >
          <BookHeart aria-hidden className="size-5" /> {ta("nav.healthBook", {}, lang)}
        </Link>
        <Link
          href="/nearby"
          onClick={onNavigate}
          aria-current={pathname === "/nearby" ? "page" : undefined}
          className={cn(item, pathname === "/nearby" && "bg-card")}
          data-testid="nearby-link"
        >
          <MapPin aria-hidden className="size-5" /> {ta("nav.nearby", {}, lang)}
        </Link>
        {(clinics.data?.length ?? 0) > 0 && (
          <Link
            href="/clinic"
            onClick={onNavigate}
            aria-current={pathname.startsWith("/clinic") ? "page" : undefined}
            className={cn(item, pathname.startsWith("/clinic") && "bg-card")}
            data-testid="clinic-link"
          >
            <Building2 aria-hidden className="size-5" /> {ta("nav.clinic", {}, lang)}
          </Link>
        )}
        <Link
          href="/profile"
          onClick={onNavigate}
          aria-current={pathname === "/profile" ? "page" : undefined}
          className={cn(item, pathname === "/profile" && "bg-card")}
        >
          <Settings aria-hidden className="size-5" /> {ta("nav.settings", {}, lang)}
        </Link>
        {user && (
          <div className="flex items-center gap-3 border-t px-3 pt-3" data-testid="drawer-profile">
            <Avatar name={user.displayName} email={user.email} className="size-10 text-base" />
            <span className="min-w-0 flex-1 leading-tight">
              <span className="block truncate text-sm font-bold">{user.displayName || user.email}</span>
              {user.displayName && <span className="block truncate text-xs text-muted-foreground">{user.email}</span>}
            </span>
            <ThemeFlip />
          </div>
        )}
      </div>
    </div>
  );
}
