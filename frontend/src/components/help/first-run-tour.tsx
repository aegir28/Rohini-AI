"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { FileUp, Send, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/features/auth/auth-context";
import { useUiLang } from "@/features/family/language";
import { MODE_EVENT, readStoredMode } from "@/features/role/role";
import { thp } from "@/i18n/help-text";

const KEY = "rohini.tour.v1";
export const TOUR_EVENT = "rohini-tour";
const STEPS = [FileUp, Sparkles, Send] as const;

const keyFor = (account: string) => `${KEY}:${account.trim().toLowerCase()}`;

export function tourSeen(account: string): boolean {
  try {
    return window.localStorage.getItem(keyFor(account)) !== null;
  } catch {
    return true; // storage blocked: never nag on every visit
  }
}

export function markTourSeen(account: string): void {
  try {
    window.localStorage.setItem(keyFor(account), "1");
  } catch {
    /* the tour may show again; harmless */
  }
  window.dispatchEvent(new Event(TOUR_EVENT));
}

/** Lets the Help page show the tour again. */
export function resetTour(account: string): void {
  try {
    window.localStorage.removeItem(keyFor(account));
  } catch {
    /* nothing to do */
  }
  window.dispatchEvent(new Event(TOUR_EVENT));
}

/**
 * Three short cards, once, on a patient's first visit to Home: add reports, get a short answer, take it to a doctor.
 * "Skip" is always there, and it never comes back on its own (the Help page can show it again). It waits until the person
 * has said how they use the app, and is never shown to a clinic or the owner.
 */
export function FirstRunTour() {
  const lang = useUiLang();
  const pathname = usePathname();
  const account = useAuth().user?.email ?? "";
  const [show, setShow] = useState(false);
  const [step, setStep] = useState(0);

  useEffect(() => {
    const check = () => {
      const open = pathname.replace(/\/+$/, "") === "/home" && !tourSeen(account) && readStoredMode(account) === "patient";
      setShow(open);
      if (open) setStep(0);
    };
    check();
    window.addEventListener(MODE_EVENT, check);
    window.addEventListener(TOUR_EVENT, check);
    return () => {
      window.removeEventListener(MODE_EVENT, check);
      window.removeEventListener(TOUR_EVENT, check);
    };
  }, [pathname, account]);

  if (!show) return null;

  const n = step + 1;
  const last = step === STEPS.length - 1;
  const Icon = STEPS[step]!;
  return (
    <div
      role="dialog"
      aria-labelledby="tour-title"
      data-testid="first-run-tour"
      className="fixed inset-x-3 bottom-3 z-50 mx-auto max-w-md space-y-4 rounded-2xl border bg-card p-5 shadow-xl"
    >
      <div className="flex items-center gap-3">
        <span className="grid size-12 shrink-0 place-items-center rounded-full bg-secondary text-secondary-foreground">
          <Icon aria-hidden className="size-6" />
        </span>
        <div className="min-w-0">
          <p className="text-sm text-muted-foreground" data-testid="tour-step">{thp("tour.step", { n, total: STEPS.length }, lang)}</p>
          <h2 id="tour-title" className="text-lg text-ink">{thp(`tour.${n}.title`, {}, lang)}</h2>
        </div>
      </div>
      <p className="text-base text-muted-foreground">{thp(`tour.${n}.body`, {}, lang)}</p>
      <div className="flex items-center gap-3">
        <div aria-hidden className="mr-auto flex gap-1.5">
          {STEPS.map((_, i) => (
            <span key={i} className={`size-2 rounded-full ${i === step ? "bg-primary" : "bg-border"}`} />
          ))}
        </div>
        <Button variant="ghost" className="h-12 rounded-2xl" onClick={() => markTourSeen(account)}>{thp("tour.skip", {}, lang)}</Button>
        <Button
          size="lg"
          className="h-12 rounded-2xl px-6"
          onClick={() => (last ? markTourSeen(account) : setStep(step + 1))}
        >
          {last ? thp("tour.start", {}, lang) : thp("tour.next", {}, lang)}
        </Button>
      </div>
    </div>
  );
}
