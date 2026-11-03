import Link from "next/link";
import { LogoMark } from "@/components/layout/logo";
import { BRAND } from "@/config/brand";
import { CTA_HREF, CTA_LABEL } from "./content";
import { t } from "@/i18n";

/** A quiet top bar: the name on the left, "Sign in" and the one main button on the right. */
export function LandingHeader() {
  return (
    <header className="mx-auto flex w-full max-w-6xl items-center justify-between px-5 pb-2 pt-12 sm:px-8">
      <Link href="/" className="flex items-center gap-2.5 rounded-lg" aria-label={`${BRAND.name} home`}>
        <LogoMark className="size-7" />
        <span className="font-serif text-2xl tracking-tight text-[#faf9f5]">{BRAND.name}</span>
      </Link>
      <nav aria-label={t("nav.primary")} className="flex items-center gap-1 sm:gap-2">
        <Link href="/#how-it-works" className="hidden rounded-lg px-3 py-2 text-sm text-[#b8b5a8] transition-colors hover:text-[#faf9f5] md:block">
          {t("nav.howItWorks")}
        </Link>
        <Link href="/#safety" className="hidden rounded-lg px-3 py-2 text-sm text-[#b8b5a8] transition-colors hover:text-[#faf9f5] md:block">
          {t("nav.safety")}
        </Link>
        <Link href="/login" className="rounded-lg px-3 py-2 text-sm text-[#faf9f5] transition-colors hover:bg-white/5">
          {t("nav.signIn")}
        </Link>
        <Link href={CTA_HREF} className="hidden rounded-lg bg-[#faf9f5] px-4 py-2 text-sm font-medium text-[#1f1e1d] transition-colors hover:bg-white sm:block">
          {CTA_LABEL}
        </Link>
      </nav>
    </header>
  );
}
