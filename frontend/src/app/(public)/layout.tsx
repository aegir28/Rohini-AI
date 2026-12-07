import Link from "next/link";
import { LogoMark } from "@/components/layout/logo";
import { BRAND } from "@/config/brand";
import { PUBLIC_PAGES } from "@/content/public-pages";

/** The information pages (privacy, terms, safety …). Google sign-in is the only way in, so the only call to action is "Sign in". */
export default function PublicLayout({ children }: { children: React.ReactNode }) {
  // In the phone app these pages are plain screens with their own Back button: no website header or footer.
  if (process.env.NEXT_PUBLIC_TARGET === "app") return <main id="main">{children}</main>;
  return (
    <>
      <header className="sticky top-0 z-30 border-b bg-background/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <Link href="/" className="inline-flex min-h-11 items-center gap-2" aria-label={`${BRAND.name} home`}>
            <LogoMark className="h-8" />
            <span className="font-heading text-xl">{BRAND.name}</span>
          </Link>
          <Link href="/welcome" className="inline-flex min-h-11 items-center rounded-full bg-primary px-5 text-sm font-medium text-primary-foreground">
            Sign in
          </Link>
        </div>
      </header>
      <main id="main">{children}</main>
      <footer className="bg-card pb-14">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-8 text-sm text-muted-foreground sm:px-6">
          <p>© {new Date().getFullYear()} {BRAND.name}.</p>
          <p className="max-w-md">Rohini AI gives AI-assisted information. It is not a doctor and does not replace one. In an emergency call 112 or 108.</p>
          <nav aria-label="Information" className="flex w-full flex-wrap gap-x-5 gap-y-2">
            {PUBLIC_PAGES.map((p) => (
              <Link key={p.slug} href={`/${p.slug}`} className="inline-flex min-h-11 items-center underline-offset-4 hover:underline">
                {p.title}
              </Link>
            ))}
          </nav>
        </div>
      </footer>
    </>
  );
}
