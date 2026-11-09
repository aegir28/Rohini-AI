"use client";

import { Suspense, useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { House, Settings } from "lucide-react";
import { SafetyButton } from "@/components/app/safety-sheet";
import { caseTitle } from "@/components/case/case-row";
import { useCases } from "@/features/case/hooks";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { useCurrentCaseId } from "@/lib/case-routes";
import dynamic from "next/dynamic";
import { CreditsSheet } from "@/components/credits/credits-info-dialog";
import { LoadingState } from "@/components/medical/states";
import { useAuth } from "@/features/auth/auth-context";
import { applyTextSize, readTextSize } from "@/features/settings/preferences";
import { guardRedirect } from "@/lib/auth/redirect";
import { Onboarding } from "@/components/profile/onboarding";
import { useSelfProfile } from "@/features/profile/hooks";
import { Logo } from "./logo";

// The website's "Add credits" window. The app build removes this branch, so no payment code or text is shipped in it.
// A build with NEXT_PUBLIC_BUY_CREDITS=false does the same: it shows the information sheet and sells nothing.
const BuyCreditsDialog = process.env.NEXT_PUBLIC_TARGET === "app" || process.env.NEXT_PUBLIC_BUY_CREDITS === "false"
  ? () => null
  : dynamic(() => import("@/components/credits/buy-credits-dialog").then((m) => m.BuyCreditsDialog));

/** The open case's title, or the logo on every other screen. */
function HeaderTitle() {
  const cases = useCases();
  const currentCase = useCurrentCaseId();
  const current = currentCase ? cases.data?.find((c) => c.id === currentCase) : undefined;
  return current ? <>{caseTitle(current)}</> : <Logo href="/home" />;
}

/**
 * The signed-in frame: one slim header (the open case's title, Home, Settings and the small safety button) over one
 * centred column. There is no history pane: recent reviews are on Home. The disclaimer is shown once, on the Result.
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  const { status, user, wakeup, retry } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const profile = useSelfProfile(status === "authed");
  const lang = useUiLang();

  useEffect(() => {
    const to = guardRedirect(status, user);
    if (to) router.replace(to);
  }, [status, user, pathname, router]);

  useEffect(() => {
    applyTextSize(readTextSize());
  }, []);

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
            <p className="text-base text-muted-foreground">{ta("state.waking", {}, lang)}</p>
            {wakeup === "failed" && (
              <button type="button" onClick={retry} className="min-h-12 rounded-full border px-6 py-2 text-base font-medium hover:bg-secondary">
                {ta("state.tryAgain", {}, lang)}
              </button>
            )}
          </div>
        )}
        <LoadingState rows={2} />
      </main>
    );
  }

  return (
    <div className="flex min-h-dvh flex-col">
      <header data-no-print className="no-print sticky top-0 z-30 border-b bg-background/95 backdrop-blur">
        <div className="mx-auto flex w-full max-w-3xl items-center gap-1 px-2 py-1">
          <p className="min-w-0 flex-1 truncate px-2 text-lg font-medium text-ink" data-testid="header-title">
            {/* Reading the open case from the address needs a Suspense boundary in the app's static export. */}
            <Suspense fallback={<Logo href="/home" />}><HeaderTitle /></Suspense>
          </p>
          <Link href="/home" aria-label={ta("nav.home", {}, lang)} className="inline-flex size-10 shrink-0 items-center justify-center rounded-full text-foreground hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring">
            <House aria-hidden className="size-5" />
          </Link>
          <Link href="/profile" aria-label={ta("nav.settings", {}, lang)} className="inline-flex size-10 shrink-0 items-center justify-center rounded-full text-foreground hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring">
            <Settings aria-hidden className="size-5" />
          </Link>
          <SafetyButton />
        </div>
      </header>

      <main id="main" className="mx-auto w-full max-w-3xl flex-1 px-5 pb-8 pt-4 sm:pt-6">
        {children}
      </main>
      {process.env.NEXT_PUBLIC_TARGET === "app" || process.env.NEXT_PUBLIC_BUY_CREDITS === "false" ? <CreditsSheet /> : <BuyCreditsDialog />}
    </div>
  );
}
