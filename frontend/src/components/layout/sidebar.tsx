"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { CreditCard, Settings, SquarePen } from "lucide-react";
import { caseTitle } from "@/components/case/case-row";
import { LoadingState } from "@/components/medical/states";
import { useCases } from "@/features/case/hooks";
import { buyCreditsEnabled } from "@/features/credits/buy-flag";
import { openBuyCredits, useCredits } from "@/features/credits/hooks";
import { useUiLang } from "@/features/family/language";
import { creditsLabel, tcr } from "@/i18n/credits-text";
import { cn } from "@/lib/utils";
import { Logo } from "./logo";
import { ThemeSwitch } from "./theme-switch";

const item =
  "flex h-10 w-full items-center gap-3 rounded-xl px-3 text-sm font-medium transition-colors hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring";

/**
 * The left pane: a new conversation, the history of earlier ones, and (at the bottom) credits, settings and the theme.
 * The same pane is the drawer on a phone. `onNavigate` lets the drawer close after a choice.
 */
export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const cases = useCases();
  const credits = useCredits();
  const lang = useUiLang();
  const balance = credits.data?.balance;

  return (
    <div className="flex h-full min-h-0 flex-col gap-3 p-3">
      <div className="flex items-center justify-between px-1 pt-1">
        <Logo href="/home" />
      </div>

      <Link href="/home" onClick={onNavigate} className={cn(item, "border bg-card text-foreground")}>
        <SquarePen aria-hidden className="size-4" /> New chat
      </Link>

      <nav aria-label="Your conversations" className="min-h-0 flex-1 overflow-y-auto">
        {cases.status === "loading" && !cases.data && <LoadingState rows={2} />}
        <ul className="space-y-0.5">
          {(cases.data ?? []).map((c) => {
            const here = pathname === `/cases/${c.id}` || pathname.startsWith(`/cases/${c.id}/`);
            return (
              <li key={c.id}>
                <Link
                  href={`/cases/${c.id}`}
                  onClick={onNavigate}
                  aria-current={here ? "page" : undefined}
                  className={cn(
                    "flex h-10 items-center gap-2 rounded-xl px-3 text-sm text-foreground/90 transition-colors hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring",
                    here && "bg-secondary font-medium",
                  )}
                >
                  <span className="min-w-0 flex-1 truncate">{caseTitle(c)}</span>
                  {c.status === "processing" && (
                    <span role="img" aria-label="Reviewing" className="size-2 shrink-0 animate-pulse rounded-full bg-fact motion-reduce:animate-none" />
                  )}
                </Link>
              </li>
            );
          })}
        </ul>
        {cases.status === "success" && (cases.data?.length ?? 0) === 0 && (
          <p className="px-3 py-2 text-sm text-muted-foreground">Your conversations will appear here.</p>
        )}
      </nav>

      <div className="space-y-1 border-t pt-3">
        {buyCreditsEnabled() ? (
          <button type="button" onClick={() => { openBuyCredits(); onNavigate?.(); }} className={cn(item, "justify-between")} data-testid="credits-button">
            <span className="flex items-center gap-3">
              <CreditCard aria-hidden className="size-4" />
              <span>{balance === undefined ? tcr("credits.add", {}, lang) : creditsLabel(balance, lang)}</span>
            </span>
            <span className="text-xs font-normal text-primary">{tcr("credits.add", {}, lang)}</span>
          </button>
        ) : (
          balance !== undefined && (
            <p className={cn(item, "cursor-default")} data-testid="credits-balance">
              <CreditCard aria-hidden className="size-4" />
              <span>{creditsLabel(balance, lang)}</span>
            </p>
          )
        )}
        <Link
          href="/profile"
          onClick={onNavigate}
          aria-current={pathname === "/profile" ? "page" : undefined}
          className={cn(item, pathname === "/profile" && "bg-secondary")}
        >
          <Settings aria-hidden className="size-4" /> Settings
        </Link>
        <div className="px-1 pt-1">
          <ThemeSwitch />
        </div>
      </div>
    </div>
  );
}
