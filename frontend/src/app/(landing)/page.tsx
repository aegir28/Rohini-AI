import Link from "next/link";
import { CTA_HREF, CTA_LABEL, HEADLINE, SUBLINE } from "@/components/landing/content";
import { LogoMark } from "@/components/layout/logo";
import { WakeBackend } from "@/components/layout/wake-backend";
import { BRAND } from "@/config/brand";
import { t } from "@/i18n";

const steps = () => [
  { title: t("land.s1"), body: t("land.s1b") },
  { title: t("upload.title"), body: t("land.s2b") },
  { title: t("land.s3"), body: t("land.s3b") },
];

/** The phone app's first screen: everything fits without moving. The longer story lives in "How it works" under Settings. */
function AppWelcome() {
  return (
    <section className="flex min-h-dvh flex-col items-center justify-center gap-7 px-6 py-8 text-center">
      <WakeBackend />
      <LogoMark className="size-16" />
      <h1 className="max-w-md font-serif text-[2.1rem] font-normal leading-[1.1] tracking-tight">{HEADLINE}</h1>
      <p className="max-w-sm text-base text-[#b8b5a8]">{SUBLINE}</p>
      <div className="w-full max-w-sm space-y-3">
        <Link href={CTA_HREF} className="block w-full rounded-xl bg-[#faf9f5] px-5 py-3.5 text-base font-medium text-[#1f1e1d]">{CTA_LABEL}</Link>
        <Link href="/login" className="block w-full rounded-xl border border-white/10 bg-white/5 px-5 py-3.5 text-base">{t("nav.signIn")}</Link>
      </div>
      <p className="max-w-xs text-xs text-[#b8b5a8]">
        {t("land.top")}
      </p>
    </section>
  );
}

export default function LandingPage() {
  if (process.env.NEXT_PUBLIC_TARGET === "app") return <AppWelcome />;
  return (
    <>
      <WakeBackend />

      <section className="mx-auto flex max-w-6xl flex-col items-center px-5 pb-24 pt-16 text-center sm:px-8 sm:pt-24">
        <h1 className="max-w-3xl font-serif text-[2.6rem] font-normal leading-[1.08] tracking-tight sm:text-6xl">{HEADLINE}</h1>
        <p className="mt-6 max-w-xl text-lg text-[#b8b5a8]">{SUBLINE}</p>

        <div className="mt-10 w-full max-w-md rounded-3xl border border-white/10 bg-white/[0.03] p-5">
          <Link
            href={CTA_HREF}
            className="block w-full rounded-xl bg-[#faf9f5] px-5 py-3.5 text-base font-medium text-[#1f1e1d] transition-colors hover:bg-white"
          >
            {CTA_LABEL}
          </Link>
          <Link
            href="/login"
            className="mt-3 block w-full rounded-xl border border-white/10 bg-white/5 px-5 py-3.5 text-base transition-colors hover:bg-white/10"
          >
            {t("nav.signIn")}
          </Link>
          <p className="mt-4 text-sm text-[#b8b5a8]">{t("land.free")}</p>
        </div>
      </section>

      <section id="how-it-works" className="border-t border-white/10">
        <div className="mx-auto max-w-6xl px-5 py-20 sm:px-8">
          <h2 className="mb-12 max-w-xl font-serif text-3xl font-normal sm:text-4xl">{t("land.simple")}</h2>
          <ol className="grid gap-10 sm:grid-cols-3">
            {steps().map((s, i) => (
              <li key={s.title} className="space-y-2">
                <p className="tabular font-serif text-4xl text-[#d97757]">{i + 1}</p>
                <h3 className="text-xl">{s.title}</h3>
                <p className="text-[#b8b5a8]">{s.body}</p>
              </li>
            ))}
          </ol>
          <p className="mt-12 max-w-xl text-[#b8b5a8]">
            {t("land.perspectives")}
          </p>
        </div>
      </section>

      <section id="safety" className="border-t border-white/10">
        <div className="mx-auto max-w-3xl space-y-6 px-5 py-20 text-center sm:px-8">
          <h2 className="font-serif text-3xl font-normal sm:text-4xl">{t("land.help")}</h2>
          <p className="text-lg text-[#b8b5a8]">
            {BRAND.name} {t("land.doesnt")}
          </p>
          <p className="text-[#b8b5a8]">
            {t("land.urgent")}
          </p>
        </div>
      </section>
    </>
  );
}
