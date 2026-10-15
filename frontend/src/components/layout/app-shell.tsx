"use client";

import { useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { MessageSquarePlus, UserRound } from "lucide-react";
import { LoadingState } from "@/components/medical/states";
import { useAuth } from "@/features/auth/auth-context";
import { STARTING_MESSAGE } from "@/features/auth/load-me";
import { applyTextSize, readTextSize } from "@/features/settings/preferences";
import { guardRedirect } from "@/lib/auth/redirect";
import { HistorySheet } from "./history-sheet";
import { ThemeSwitch } from "./theme-switch";
import { Logo } from "./logo";

/** Authenticated frame: one slim top bar (history, new conversation, profile) and the page. */
export function AppShell({ children }: { children: React.ReactNode }) {
  const { status, user, wakeup, retry } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    const to = guardRedirect(status, user);
    if (to) router.replace(to);
    if (status === "authed" && user && !user.consentedAt && pathname !== "/home" && pathname !== "/welcome") {
      router.replace("/home");
    }
  }, [status, user, pathname, router]);

  useEffect(() => {
    applyTextSize(readTextSize());
  }, []);

  if (status !== "authed" || !user?.consentedAt) {
    return (
      <main id="main" className="mx-auto max-w-2xl p-6">
        {wakeup !== "idle" && (
          <div role="status" className="mb-4 space-y-3 text-center">
            <p className="text-base text-muted-foreground">{STARTING_MESSAGE}</p>
            {wakeup === "failed" && (
              <button type="button" onClick={retry} className="rounded-full border px-5 py-2 text-sm font-medium hover:bg-secondary">
                Try again
              </button>
            )}
          </div>
        )}
        <LoadingState rows={2} />
      </main>
    );
  }

  return (
    <>
      <header data-no-print className="no-print sticky top-8 z-30 border-b bg-background/90 backdrop-blur">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-2 px-4 py-2 sm:px-5 sm:py-3">
          <div className="flex items-center gap-1">
            <HistorySheet />
            <Logo href="/home" className="ml-1" />
          </div>
          <nav aria-label="Main" className="flex items-center gap-1">
            <ThemeSwitch />
            <Link
              href="/home"
              className="inline-flex h-10 items-center gap-2 rounded-full px-3 text-sm font-medium text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
            >
              <MessageSquarePlus aria-hidden className="size-5" />
              <span className="hidden sm:inline">New</span>
              <span className="sr-only sm:hidden">New conversation</span>
            </Link>
            <Link
              href="/profile"
              className="inline-flex h-10 items-center gap-2 rounded-full px-3 text-sm font-medium text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
            >
              <UserRound aria-hidden className="size-5" />
              <span className="hidden sm:inline">Profile</span>
              <span className="sr-only sm:hidden">Profile</span>
            </Link>
          </nav>
        </div>
      </header>

      <main id="main" className="mx-auto max-w-3xl px-5 pb-6 pt-4 sm:pb-24 sm:pt-6">
        {children}
      </main>
    </>
  );
}
