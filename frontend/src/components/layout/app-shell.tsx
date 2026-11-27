"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Menu, SquarePen } from "lucide-react";
import { SafetyButton } from "@/components/app/safety-sheet";
import { caseTitle } from "@/components/case/case-row";
import { useCases } from "@/features/case/hooks";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { caseHref, useCurrentCaseId } from "@/lib/case-routes";
import dynamic from "next/dynamic";
import { CreditsSheet } from "@/components/credits/credits-info-dialog";
import { Sheet, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { LoadingState } from "@/components/medical/states";
import { useAuth } from "@/features/auth/auth-context";
import { applyTextSize, readTextSize } from "@/features/settings/preferences";
import { guardRedirect } from "@/lib/auth/redirect";
import { Onboarding } from "@/components/profile/onboarding";
import { TestVersionFirstRun, useTestNoticeAccepted } from "@/components/app/test-version-notice";
import { useSelfProfile } from "@/features/profile/hooks";
import { refreshPush } from "@/features/push/push";
import { NearbyFirstRunPrompt } from "@/components/nearby/first-run-prompt";
import { ModeSidebar, RoleChooser } from "@/components/role/role-parts";
import { HOME } from "@/features/role/role";
import { useRole } from "@/features/role/use-role";
import { Sidebar } from "./sidebar";
import { Logo } from "./logo";
import { t } from "@/i18n";
import { NoticeBell } from "@/components/visit/notices";
import { visitFlowEnabled } from "@/lib/visit-flow";
import { safePushOpenPath } from "@/lib/push-open";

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

/** The open case's title in the page's top bar on a computer; nothing on Home. */
function DesktopTitle() {
  const cases = useCases();
  const currentCase = useCurrentCaseId();
  const current = currentCase ? cases.data?.find((c) => c.id === currentCase) : undefined;
  return current ? <>{caseTitle(current)}</> : null;
}

/**
 * The signed-in frame, laid out like any chat product: a left pane (new case, history, credits, settings) and one
 * centred column. On a phone the pane is a drawer behind the menu button. The disclaimer is shown once, on the Result.
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  const { status, user, wakeup, retry } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [drawer, setDrawer] = useState(false);
  const profile = useSelfProfile(status === "authed");
  const lang = useUiLang();
  const [noticeAccepted, acceptNotice] = useTestNoticeAccepted();

  useEffect(() => {
    const to = guardRedirect(status, user);
    if (to) router.replace(to);
  }, [status, user, pathname, router]);

  useEffect(() => {
    applyTextSize(readTextSize());
  }, []);

  useEffect(() => setDrawer(false), [pathname]);

  // Signed in on the phone app with notifications on: keep the server's copy of this phone's token current (silent).
  const email = user?.email;
  useEffect(() => {
    if (status === "authed" && email) void refreshPush(email, lang);
  }, [status, email, lang]);

  // Tapping a "your summary is ready" notice opens that case. The shell hands over a case id (UUID only); the case page
  // itself still checks it belongs to the signed-in account. Used once.
  useEffect(() => {
    if (status !== "authed") return;
    const open = () => {
      const w = window as unknown as { __rohiniOpenCaseId?: string };
      const id = w.__rohiniOpenCaseId;
      w.__rohiniOpenCaseId = undefined;
      if (id && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)) router.push(caseHref(id));
    };
    open(); // the tap may have started the app before this screen was ready
    window.addEventListener("rohini-open-case", open);
    return () => window.removeEventListener("rohini-open-case", open);
  }, [status, router]);

  // Tapping an appointment or visit notice opens that booking or request. The Android shell builds the path from a UUID;
  // only the two known shapes are followed (lib/push-open.ts). Used once.
  useEffect(() => {
    if (status !== "authed") return;
    const open = () => {
      const w = window as unknown as { __rohiniOpenPath?: string };
      const path = safePushOpenPath(w.__rohiniOpenPath);
      w.__rohiniOpenPath = undefined;
      if (path) router.push(path);
    };
    open(); // the tap may have started the app before this screen was ready
    window.addEventListener("rohini-open-path", open);
    return () => window.removeEventListener("rohini-open-path", open);
  }, [status, router]);

  // The test-version notice comes first, on every device until it is accepted (and again after a sign-out).
  if (status === "authed" && user && noticeAccepted === false) return <TestVersionFirstRun onDone={acceptNotice} />;

  // First sign-in, or an account whose own age and sex are still missing: the one "about you" screen, in place. It never
  // shows again once saved, and a failed read of the profile never locks anyone out.
  if (status === "authed" && user && noticeAccepted !== null && (!user.consentedAt || profile.incomplete) && !profile.loading) {
    return <Onboarding self={profile.self} />;
  }

  if (status !== "authed" || profile.loading || noticeAccepted === null) {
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

  return <Frame drawer={drawer} setDrawer={setDrawer}>{children}</Frame>;
}

/** The signed-in frame in whichever view the account is in: patient, clinic or owner. */
function Frame({ children, drawer, setDrawer }: { children: React.ReactNode; drawer: boolean; setDrawer: (open: boolean) => void }) {
  const lang = useUiLang();
  const router = useRouter();
  const pathname = usePathname();
  const role = useRole();
  const atHome = pathname.replace(/\/+$/, "") === "/home";

  // A clinic member or the owner starts in their own view, not on the patient's Home.
  useEffect(() => {
    if (!role.loading && atHome && role.mode !== "patient") router.replace(HOME[role.mode]);
  }, [role.loading, role.mode, atHome, router]);

  const menu = (onNavigate?: () => void) =>
    role.mode === "patient" ? <Sidebar onNavigate={onNavigate} /> : <ModeSidebar mode={role.mode} onNavigate={onNavigate} />;
  const choosing = atHome && role.needsChoice;

  return (
    <div className="flex min-h-dvh">
      <aside data-no-print aria-label={t("nav.sidebar")} className="no-print sticky top-0 hidden h-dvh w-72 shrink-0 border-r bg-sidebar md:block">
        {menu()}
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header data-no-print className="no-print sticky top-0 z-30 flex items-center gap-1 border-b bg-background/95 px-1 py-1 backdrop-blur md:hidden">
          <Sheet open={drawer} onOpenChange={setDrawer}>
            <SheetTrigger className="inline-flex size-12 shrink-0 items-center justify-center rounded-full text-foreground hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring" aria-label={ta("nav.menu", {}, lang)}>
              <Menu aria-hidden className="size-6" />
            </SheetTrigger>
            <SheetContent side="left" showCloseButton={false} className="w-[85%] gap-0 bg-sidebar p-0 sm:max-w-xs" data-testid="drawer">
              <SheetTitle className="sr-only">{ta("nav.menuTitle", {}, lang)}</SheetTitle>
              <SheetDescription className="sr-only">{ta("nav.menuNote", {}, lang)}</SheetDescription>
              {menu(() => setDrawer(false))}
            </SheetContent>
          </Sheet>
          <p className="min-w-0 flex-1 truncate px-1 text-lg font-medium text-ink" data-testid="header-title">
            {/* Reading the open case from the address needs a Suspense boundary in the app's static export. */}
            <Suspense fallback={<Logo href="/home" />}><HeaderTitle /></Suspense>
          </p>
          <SafetyButton />
          {visitFlowEnabled() && role.mode === "patient" && <NoticeBell />}
          <Link href="/home" aria-label={ta("nav.newCase", {}, lang)} className="inline-flex size-12 shrink-0 items-center justify-center rounded-full text-foreground hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring">
            <SquarePen aria-hidden className="size-5" />
          </Link>
        </header>

        {/* On a computer the safety button sits top-right of the page, like the account menu in a chat product. */}
        <div data-no-print className="no-print sticky top-0 z-20 hidden justify-between px-4 py-2 md:flex">
          <p className="min-w-0 truncate pt-1 text-base font-medium text-ink" data-testid="header-title-desktop">
            <Suspense fallback={null}><DesktopTitle /></Suspense>
          </p>
          <div className="flex items-center">
            {visitFlowEnabled() && role.mode === "patient" && <NoticeBell />}
            <SafetyButton />
          </div>
        </div>

        <main id="main" className="mx-auto w-full max-w-3xl flex-1 px-5 pb-8 pt-4 sm:pt-6">
          {choosing ? <RoleChooser /> : children}
        </main>
      </div>
      {process.env.NEXT_PUBLIC_TARGET === "app" || process.env.NEXT_PUBLIC_BUY_CREDITS === "false" ? <CreditsSheet /> : <BuyCreditsDialog />}
      <NearbyFirstRunPrompt />
    </div>
  );
}
