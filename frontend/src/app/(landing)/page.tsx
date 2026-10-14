import Link from "next/link";
import { ScrollScenes } from "@/components/landing/scroll-scenes";
import { CTA_HREF, CTA_LABEL } from "@/components/landing/content";
import { WakeBackend } from "@/components/layout/wake-backend";
import { BRAND } from "@/config/brand";

const STEPS = [
  { title: "Tell us what you need", body: "A few simple questions about what you want to understand." },
  { title: "Add your reports", body: "Upload what you have: reports, scans, prescriptions." },
  { title: "Get a clear summary", body: "A plain-language report, and the questions worth asking your doctor." },
];

export default function LandingPage() {
  return (
    <>
      <WakeBackend />
      <ScrollScenes />

      <section id="how-it-works" className="bg-[#14171c]">
        <div className="mx-auto max-w-6xl px-5 py-[88px] sm:px-6">
          <h2 className="mb-12 max-w-xl font-heading text-3xl font-light sm:text-4xl">Simple on the surface. Careful underneath.</h2>
          <ol className="grid gap-10 sm:grid-cols-3">
            {STEPS.map((s, i) => (
              <li key={s.title} className="space-y-2">
                <p className="tabular font-heading text-4xl font-light text-[#2ec4b6]">{i + 1}</p>
                <h3 className="text-xl">{s.title}</h3>
                <p className="text-[#b4bcc6]">{s.body}</p>
              </li>
            ))}
          </ol>
          <Link href={CTA_HREF} className="landing-btn mt-12 inline-block px-8 py-3.5 text-base">
            {CTA_LABEL}
          </Link>
        </div>
      </section>

      <section id="safety" className="mx-auto max-w-3xl space-y-6 px-5 py-[88px] text-center sm:px-6">
        <h2 className="font-heading text-3xl font-light sm:text-4xl">Here to help you prepare. Not to replace your doctor.</h2>
        <p className="text-lg text-[#b4bcc6]">
          {BRAND.name} doesn’t diagnose, prescribe, or tell you what to do. It shows you where things are clear, where they’re uncertain,
          and where they differ, so you can ask better questions.
        </p>
        <p className="text-[#b4bcc6]">
          If you ever have urgent symptoms, such as chest pain right now or trouble breathing, please call 112 or 108 or go to the nearest
          emergency department. Don’t wait for an online tool.
        </p>
      </section>
    </>
  );
}
