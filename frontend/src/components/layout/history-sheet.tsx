"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { History, MessageSquarePlus } from "lucide-react";
import { caseStatusLine, caseTitle } from "@/components/case/case-row";
import { ErrorState, LoadingState } from "@/components/medical/states";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { useCases } from "@/features/case/hooks";
import { cn } from "@/lib/utils";

/** Past conversations: secondary, one tap away, closed after you pick one. */
export function HistorySheet() {
  const [open, setOpen] = useState(false);
  const pathname = usePathname();
  const cases = useCases();

  useEffect(() => setOpen(false), [pathname]);

  // Statuses change while a review runs: read them again whenever the list is opened.
  const { reload } = cases;
  useEffect(() => {
    if (open) reload();
  }, [open, reload]);

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger
        className="inline-flex h-10 items-center gap-2 rounded-full px-3 text-sm font-medium text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
      >
        <History aria-hidden className="size-5" />
        <span className="hidden sm:inline">History</span>
        <span className="sr-only sm:hidden">History</span>
      </SheetTrigger>
      <SheetContent side="left" className="w-[88%] sm:max-w-sm">
        <SheetHeader className="pr-12">
          <SheetTitle className="font-heading text-xl">Your conversations</SheetTitle>
          <SheetDescription>Pick up where you left off.</SheetDescription>
        </SheetHeader>
        <div className="flex-1 overflow-y-auto px-2 pb-4">
          <Link
            href="/home"
            className="mb-2 flex items-center gap-3 rounded-xl px-3 py-3 text-base font-medium text-primary hover:bg-secondary/70 focus-visible:bg-secondary/70"
          >
            <MessageSquarePlus aria-hidden className="size-5" /> New conversation
          </Link>
          {cases.status === "loading" && <div className="px-2"><LoadingState rows={2} /></div>}
          {cases.status === "error" && <ErrorState onRetry={cases.reload} />}
          {cases.status === "success" && (cases.data?.length ?? 0) === 0 && (
            <p className="px-3 py-4 text-muted-foreground">No conversations yet.</p>
          )}
          <ul>
            {(cases.data ?? []).map((c) => {
              const here = pathname === `/cases/${c.id}` || pathname.startsWith(`/cases/${c.id}/`);
              return (
                <li key={c.id}>
                  <Link
                    href={`/cases/${c.id}`}
                    aria-current={here ? "page" : undefined}
                    className={cn("block rounded-xl px-3 py-3 hover:bg-secondary/70 focus-visible:bg-secondary/70", here && "bg-secondary")}
                  >
                    <span className="block truncate text-base font-medium text-ink">{caseTitle(c)}</span>
                    <span className="block text-sm text-muted-foreground">{caseStatusLine[c.status]}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      </SheetContent>
    </Sheet>
  );
}
