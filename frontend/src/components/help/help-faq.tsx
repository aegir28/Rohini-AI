"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ChevronDown, PlayCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/features/auth/auth-context";
import { useUiLang } from "@/features/family/language";
import { thp } from "@/i18n/help-text";
import { FEEDBACK_EMAIL } from "@/lib/links";
import { resetTour } from "./first-run-tour";

const QUESTIONS = [1, 2, 3, 4, 5, 6, 7, 8] as const;

/** The Help page: short answers, a way to see the first-use tour again, and how to reach us. */
export function HelpFaq() {
  const lang = useUiLang();
  const router = useRouter();
  const account = useAuth().user?.email ?? "";
  return (
    <div className="space-y-5" data-testid="help-faq">
      <p className="text-muted-foreground">{thp("help.intro", {}, lang)}</p>
      <ul className="divide-y overflow-hidden rounded-3xl border bg-card">
        {QUESTIONS.map((n) => (
          <li key={n}>
            <details className="group">
              <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between gap-3 px-4 py-3 text-base font-medium">
                <span>{thp(`help.q${n}`, {}, lang)}</span>
                <ChevronDown aria-hidden className="size-5 shrink-0 transition-transform group-open:rotate-180" />
              </summary>
              <p className="px-4 pb-4 text-base text-muted-foreground">{thp(`help.a${n}`, {}, lang)}</p>
            </details>
          </li>
        ))}
      </ul>
      <Button
        type="button"
        variant="outline"
        className="h-12 rounded-2xl"
        data-testid="replay-tour"
        onClick={() => {
          resetTour(account);
          router.push("/home");
        }}
      >
        <PlayCircle aria-hidden className="size-5" /> {thp("tour.replay", {}, lang)}
      </Button>
      <p className="text-base text-muted-foreground">
        {thp("help.contact", {}, lang)}{" "}
        <Link href={`mailto:${FEEDBACK_EMAIL}`} className="font-medium text-primary underline underline-offset-4">{FEEDBACK_EMAIL}</Link>
      </p>
    </div>
  );
}
