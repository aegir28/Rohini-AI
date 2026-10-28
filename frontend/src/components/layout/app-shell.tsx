"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Menu, SquarePen } from "lucide-react";
import dynamic from "next/dynamic";
import { CreditsInfoDialog } from "@/components/credits/credits-info-dialog";
import { LoadingState } from "@/components/medical/states";
import { Sheet, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { useAuth } from "@/features/auth/auth-context";
import { STARTING_MESSAGE } from "@/features/auth/load-me";
import { applyTextSize, readTextSize } from "@/features/settings/preferences";
import { guardRedirect } from "@/lib/auth/redirect";
import { Onboarding } from "@/components/profile/onboarding";
import { useSelfProfile } from "@/features/profile/hooks";
import { DisclaimerNote } from "./disclaimer-bar";
import { Sidebar } from "./sidebar";
import { Logo } from "./logo";

// The website's "Add credits" window. The app build removes this branch, so no payment code or text is shipped in it.
const BuyCreditsDialog = process.env.NEXT_PUBLIC_TARGET === "app"
  ? () => null
  : dynamic(() => import("@/components/credits/buy-credits-dialog").then((m) => m.BuyCreditsDialog));

/**
 * The signed-in frame, laid out like any chat product: a left pane (new chat, history, credits, settings) and one
 * centred column for the conversation. On a phone the pane is a drawer behind the menu button.
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  const { status, user, wakeup, retry } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [drawer, setDrawer] = useState(false);
  const profile = useSelfProfile(status === "authed");

  useEffect(() => {
    const to = guardRedirect(status, user);
    if (to) router.replace(to);
  }, [status, user, pathname, router]);

  useEffect(() => {
    applyTextSize(readTextSize());
  }, []);

  useEffect(() => setDrawer(false), [pathname]);

  // First sign-in, or an account whose own age and sex are still missing: the one "about you" screen, in place. It never
  // shows again once saved, and a failed read of the profile never locks anyone out.
  if (status === "authed" && user && (!user.consentedAt || profile.incomplete) && !profile.loading) {
    return <Onboarding self={profile.self} />;
  }

  if (status !== "authed" || profile.loading) {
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
    <div className="flex min-h-dvh">
      <aside data-no-print aria-label="Sidebar" className="no-print sticky top-0 hidden h-dvh w-72 shrink-0 border-r bg-card/60 md:block">
        <Sidebar />
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header data-no-print className="no-print sticky top-0 z-30 flex items-center justify-between border-b bg-background/90 px-2 py-2 backdrop-blur md:hidden">
          <Sheet open={drawer} onOpenChange={setDrawer}>
            <SheetTrigger className="inline-flex size-10 items-center justify-center rounded-full text-foreground hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring" aria-label="Open menu">
              <Menu aria-hidden className="size-5" />
            </SheetTrigger>
            <SheetContent side="left" className="w-[85%] p-0 sm:max-w-xs">
              <SheetTitle className="sr-only">Menu</SheetTitle>
              <SheetDescription className="sr-only">Your conversations, credits and settings</SheetDescription>
              <Sidebar onNavigate={() => setDrawer(false)} />
            </SheetContent>
          </Sheet>
          <Logo href="/home" />
          <Link href="/home" aria-label="New chat" className="inline-flex size-10 items-center justify-center rounded-full text-foreground hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring">
            <SquarePen aria-hidden className="size-5" />
          </Link>
        </header>

        <main id="main" className="mx-auto w-full max-w-3xl flex-1 px-5 pb-4 pt-4 sm:pt-6">
          {children}
        </main>
        <DisclaimerNote />
      </div>
      {process.env.NEXT_PUBLIC_TARGET === "app" ? <CreditsInfoDialog /> : <BuyCreditsDialog />}
    </div>
  );
}
