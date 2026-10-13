import Link from "next/link";
import { LandingHeader } from "@/components/landing/landing-header";
import { PUBLIC_PAGES } from "@/content/public-pages";
import { BRAND } from "@/config/brand";
import { t } from "@/i18n";

/** The landing page has its own dark, cinematic frame; the rest of the public pages keep theirs. */
export default function LandingLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="dark bg-[#14171c] text-[#eceff3]">
      <LandingHeader />
      <main id="main">{children}</main>
      <footer className="border-t border-white/10 bg-[#14171c] pb-14">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-8 text-sm text-[#b4bcc6] sm:px-6">
          <p>
            © {new Date().getFullYear()} {BRAND.name}. Demo built on fictional data.
          </p>
          <p className="max-w-md">{t("disclaimer.short")}</p>
          <nav aria-label="Information" className="flex w-full flex-wrap gap-x-5 gap-y-2">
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
