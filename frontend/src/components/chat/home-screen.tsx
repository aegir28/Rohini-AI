"use client";

import { useState } from "react";
import Link from "next/link";
import { ChevronRight, Plus } from "lucide-react";
import { caseStatusLine, caseTitle } from "@/components/case/case-row";
import { LoadingState } from "@/components/medical/states";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/features/auth/auth-context";
import { useCases } from "@/features/case/hooks";
import { openBuyCredits, useCredits } from "@/features/credits/hooks";
import { useUiLang } from "@/features/family/language";
import { greeting, ta } from "@/i18n/app-text";
import { creditsLabel } from "@/i18n/credits-text";
import { caseHref } from "@/lib/case-routes";
import { t, tr } from "@/i18n";
import { ChatHome } from "./chat-home";

/** Credits are only mentioned here when the person is about to run out. */
const LOW_BALANCE = 1;
const RECENT = 6;

/**
 * Home: one big "New review" button and the most recent reviews as cards. First time, with no reviews yet, it goes
 * straight to the new-review page. Credits live in Settings and only appear here when the balance is low.
 */
export function HomeScreen() {
  const cases = useCases();
  const credits = useCredits();
  const { user } = useAuth();
  const lang = useUiLang();
  const [composing, setComposing] = useState(false);

  if (cases.status === "loading" && !cases.data) return <LoadingState rows={2} />;
  const list = [...(cases.data ?? [])].sort((a, b) => Date.parse(b.updatedAt) - Date.parse(a.updatedAt)).slice(0, RECENT);
  if (composing || list.length === 0) return <ChatHome />;

  const balance = credits.data?.balance;
  const low = balance !== undefined && balance <= LOW_BALANCE;

  return (
    <div className="space-y-8 pt-6 sm:pt-12" data-testid="home-screen">
      <h1 className="serif-title text-3xl text-ink">{greeting(user?.displayName ?? null, new Date().getHours(), lang)}</h1>
      <Button size="lg" className="h-16 w-full rounded-2xl text-lg sm:w-auto sm:px-10" onClick={() => setComposing(true)} data-testid="new-review">
        <Plus aria-hidden data-icon="inline-start" /> {t("home.newReview")}
      </Button>
      {low && (
        <p className="flex flex-wrap items-center gap-3 rounded-2xl bg-uncertain-soft/70 p-4 text-base" data-testid="low-credits">
          <span className="flex-1">{creditsLabel(balance, lang)}</span>
          <button type="button" onClick={() => openBuyCredits()} className="font-medium text-primary underline underline-offset-4">{ta("credits.add", {}, lang)}</button>
        </p>
      )}
      <section aria-label={t("home.recent")} className="space-y-3">
        <h2 className="text-lg font-medium text-muted-foreground">{t("home.recent")}</h2>
        <ul className="grid gap-3 sm:grid-cols-2">
          {list.map((c) => (
            <li key={c.id}>
              <Link href={caseHref(c.id)} className="group flex h-full items-center gap-3 rounded-2xl border bg-card p-4 transition-colors hover:bg-card-raised focus-visible:outline-2 focus-visible:outline-ring">
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-heading text-lg text-ink">{caseTitle(c)}</span>
                  <span className="block text-sm text-muted-foreground">{tr(caseStatusLine[c.status])}</span>
                </span>
                <ChevronRight aria-hidden className="size-5 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5" />
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
