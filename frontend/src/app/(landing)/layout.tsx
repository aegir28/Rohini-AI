import Link from "next/link";
import { LandingHeader } from "@/components/landing/landing-header";
import { PUBLIC_PAGES } from "@/content/public-pages";
import { BRAND } from "@/config/brand";
import { t } from "@/i18n";

/** The landing page: calm, warm and plain. The rest of the public pages keep their own frame. */
export default function LandingLayout({ children }: { children: React.ReactNode }) {
  // The app opens on one calm screen: no website header, no footer of links.
  if (process.env.NEXT_PUBLIC_TARGET === "app") {
    return (
      <div className="dark min-h-dvh bg-[#1f1e1d] text-[#faf9f5]">
        <main id="main">{children}</main>
      </div>
    );
  }
  return (
    <div className="dark min-h-dvh bg-[#1f1e1d] text-[#faf9f5]">
      <LandingHeader />
      <main id="main">{children}</main>
      <footer className="border-t border-white/10 pb-14">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-8 text-sm text-[#b8b5a8] sm:px-8">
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
    </div>
  );
}
