"use client";

import { useEffect, useState } from "react";
import { Star } from "lucide-react";
import { useAuth } from "@/features/auth/auth-context";
import { useCases } from "@/features/case/hooks";
import { useUiLang } from "@/features/family/language";
import { thp } from "@/i18n/help-text";
import { PLAY_LISTING_URL } from "@/lib/links";

const KEY = "rohini.rated.v1";
const keyFor = (account: string) => `${KEY}:${account.trim().toLowerCase()}`;

function asked(account: string): boolean {
  try {
    return window.localStorage.getItem(keyFor(account)) !== null;
  } catch {
    return true; // storage blocked: never nag
  }
}

/** A person has finished enough cases to know what the app does (two), and has never been asked. */
export function shouldAskForRating(finishedCases: number, alreadyAsked: boolean): boolean {
  return finishedCases >= 2 && !alreadyAsked;
}

/**
 * One quiet card under a finished result, only after the second finished case, and only once: "Rate on Google Play" or
 * "Not now" both close it for good. Settings also has a rating row, so nobody has to wait for this.
 */
export function RatePrompt() {
  const lang = useUiLang();
  const account = useAuth().user?.email ?? "";
  const cases = useCases();
  const [show, setShow] = useState(false);
  const finished = (cases.data ?? []).filter((c) => c.status === "complete" || c.status === "partial").length;

  useEffect(() => {
    setShow(shouldAskForRating(finished, asked(account)));
  }, [finished, account]);

  if (!show) return null;
  const close = () => {
    try {
      window.localStorage.setItem(keyFor(account), "1");
    } catch {
      /* nothing to do */
    }
    setShow(false);
  };
  return (
    <section className="surface space-y-3 p-5" data-testid="rate-prompt" aria-label={thp("rate.title", {}, lang)}>
      <p className="flex items-center gap-2 text-lg text-ink">
        <Star aria-hidden className="size-5 text-primary" /> {thp("rate.title", {}, lang)}
      </p>
      <p className="text-muted-foreground">{thp("rate.body", {}, lang)}</p>
      <div className="flex flex-wrap gap-3">
        <a
          href={PLAY_LISTING_URL}
          target="_blank"
          rel="noreferrer"
          onClick={close}
          className="inline-flex h-12 items-center rounded-2xl bg-primary px-6 text-base font-medium text-primary-foreground hover:bg-primary/90"
        >
          {thp("rate.go", {}, lang)}
        </a>
        <button type="button" onClick={close} className="inline-flex h-12 items-center rounded-2xl px-4 text-base text-muted-foreground hover:text-foreground">
          {thp("rate.later", {}, lang)}
        </button>
      </div>
    </section>
  );
}
