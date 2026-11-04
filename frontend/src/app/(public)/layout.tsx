import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { SafetyBar } from "@/components/app/safety-bar";
import { Logo } from "@/components/layout/logo";
import { ScrollHeader } from "@/components/layout/scroll-header";
import { ThemeSwitch } from "@/components/layout/theme-switch";
import { PUBLIC_PAGES } from "@/content/public-pages";
import { BRAND } from "@/config/brand";
import { t } from "@/i18n";
import { cn } from "@/lib/utils";

export default function PublicLayout({ children }: { children: React.ReactNode }) {
  // In the app these pages are plain screens with their own Back button: no website header or footer.
  if (process.env.NEXT_PUBLIC_TARGET === "app") return <><SafetyBar /><main id="main">{children}</main></>;
  return (
    <>
      <ScrollHeader className="sticky top-8 z-30">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <Logo />
          <nav aria-label={t("nav.primary")} className="flex items-center gap-1 sm:gap-2">
            <ThemeSwitch />
            <Link href="/#how-it-works" className="hidden rounded-full px-4 py-2.5 text-sm font-medium text-muted-foreground transition-colors hover:text-foreground sm:block">
              {t("nav.howItWorks")}
            </Link>
            <Link href="/#safety" className="hidden rounded-full px-4 py-2.5 text-sm font-medium text-muted-foreground transition-colors hover:text-foreground sm:block">
              {t("nav.safety")}
            </Link>
            <Link href="/login" className={cn(buttonVariants({ variant: "ghost" }))}>
              {t("nav.signIn")}
            </Link>
            <Link href="/signup" className={cn(buttonVariants())}>
              {t("nav.signUp")}
            </Link>
          </nav>
        </div>
        {/* The two page sections have no room in the top bar on a phone, so they get their own slim row. */}
        <nav aria-label={t("nav.onThisPage")} className="flex justify-center gap-6 px-4 py-1.5 sm:hidden">
          <Link href="/#how-it-works" className="rounded-lg px-2 py-1.5 text-sm font-medium text-foreground/80 hover:bg-secondary">
            {t("nav.howItWorks")}
          </Link>
          <Link href="/#safety" className="rounded-lg px-2 py-1.5 text-sm font-medium text-foreground/80 hover:bg-secondary">
            {t("nav.safety")}
          </Link>
        </nav>
      </ScrollHeader>
      <main id="main">{children}</main>
      <footer className="bg-card pb-14">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-8 text-sm text-muted-foreground sm:px-6">
          <p>
            © {new Date().getFullYear()} {BRAND.name}.
          </p>
          <p className="max-w-md">{t("disclaimer.short")}</p>
          <nav aria-label={t("nav.information")} className="flex w-full flex-wrap gap-x-5 gap-y-2">
            {PUBLIC_PAGES.map((p) => (
              <Link key={p.slug} href={`/${p.slug}`} className="underline-offset-4 hover:underline">
                {p.title}
              </Link>
            ))}
          </nav>
        </div>
      </footer>
    </>
  );
}
