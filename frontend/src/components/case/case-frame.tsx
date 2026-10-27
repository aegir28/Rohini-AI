"use client";

import { useEffect, useRef } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronLeft, CircleHelp, FileText, ListChecks, MessageSquare, Scale, type LucideIcon } from "lucide-react";
import { EmptyState, LoadingState } from "@/components/medical/states";
import { useCase } from "@/features/case/hooks";
import { CASE_TABS, activeTabKey } from "@/features/case/stages";
import { t } from "@/i18n";
import { cn } from "@/lib/utils";
import { caseStatusLine } from "./case-row";
import { CaseTitleEditor } from "./case-title-editor";
import { caseHref, caseSection } from "@/lib/case-routes";

// On a phone the five tabs share the width (icon over a short label) instead of scrolling sideways, so none of them,
// "Second opinion" in particular, is ever hidden off the edge. From `sm` up the full labels are shown in a row.
const TAB_MOBILE: Record<string, { icon: LucideIcon; short: string }> = {
  overview: { icon: MessageSquare, short: "Chat" },
  analysis: { icon: ListChecks, short: "Analysis" },
  report: { icon: FileText, short: "Report" },
  questions: { icon: CircleHelp, short: "Questions" },
  "second-opinion": { icon: Scale, short: "2nd opinion" },
};

/** Title and the five-place case navigation shared by every case screen. */
export function CaseFrame({ caseId, children }: { caseId: string; children: React.ReactNode }) {
  const pathname = usePathname();
  const { data: c, status } = useCase(caseId);
  const navRef = useRef<HTMLOListElement>(null);
  const active = activeTabKey(pathname, caseId);

  // Keep the current tab visible in the horizontally scrolling nav on small screens.
  useEffect(() => {
    const list = navRef.current;
    const el = list?.querySelector<HTMLElement>('[aria-current="page"]');
    if (list && el) list.scrollLeft = el.offsetLeft - list.clientWidth / 2 + el.clientWidth / 2;
  }, [pathname, status]);

  if (status === "loading") return <LoadingState rows={2} />;
  if (!c) {
    return (
      <EmptyState
        title="We couldn’t find that case"
        body="It may have been deleted, or the link is out of date."
        action={{ label: "Back to your cases", href: "/cases" }}
      />
    );
  }

  const started = c.status !== "draft" && c.status !== "awaiting_upload";
  const href = (path: string) => caseHref(caseId, `${path}`);

  // The case's own conversation is the home of the case: it draws its own title, and every other screen of the
  // case (analysis, report, questions, second opinion) is reached from its cards.
  if (caseSection(pathname, caseId) === "") return <>{children}</>;

  return (
    <div>
      <div data-no-print className="no-print mb-6 space-y-2">
        <Link href={href("")} className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
          <ChevronLeft aria-hidden className="size-4" /> Back to the conversation
        </Link>
        <CaseTitleEditor c={c} className="text-3xl sm:text-4xl" />
        <p className="text-sm text-muted-foreground">
          Case {c.code} · {caseStatusLine[c.status]}
        </p>
      </div>

      {started && (
        <nav aria-label="This case" data-no-print className="no-print sticky top-[4.4rem] z-20 -mx-5 mb-10 border-b bg-background/95 px-5 backdrop-blur">
          <ol ref={navRef} className="grid grid-cols-5 sm:flex sm:gap-6 sm:overflow-x-auto sm:[scrollbar-width:none]">
            {CASE_TABS.map((tab) => {
              const on = tab.key === active;
              const mobile = TAB_MOBILE[tab.key];
              const Icon = mobile?.icon;
              return (
                <li key={tab.key} className="min-w-0 sm:shrink-0">
                  <Link
                    href={started && tab.key !== "overview" ? `${href("/report")}#${tab.key}` : href(tab.path)}
                    aria-current={on ? "page" : undefined}
                    aria-label={t(tab.label)}
                    className={cn(
                      "flex flex-col items-center gap-0.5 border-b-2 px-0.5 py-2 text-center text-[0.72rem] leading-tight font-medium transition-colors sm:block sm:px-0 sm:py-3 sm:text-[0.95rem] sm:leading-normal sm:whitespace-nowrap",
                      on ? "border-primary text-ink" : "border-transparent text-muted-foreground hover:text-foreground",
                    )}
                  >
                    {Icon && <Icon aria-hidden className="size-5 sm:hidden" />}
                    <span aria-hidden className="sm:hidden">{mobile?.short ?? t(tab.label)}</span>
                    <span aria-hidden className="hidden sm:inline">{t(tab.label)}</span>
                  </Link>
                </li>
              );
            })}
          </ol>
        </nav>
      )}

      {children}
    </div>
  );
}
