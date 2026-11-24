"use client";

import { useEffect, useState } from "react";
import { FlaskConical } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useUiLang } from "@/features/family/language";
import { ttv } from "@/i18n/test-version-text";

export const TEST_NOTICE_KEY = "sevoai.testNoticeAck.v1";

/** A short, always-visible line on every screen where a record can be added. Not dismissible: it is the rule. */
export function TestVersionBanner({ className = "" }: { className?: string }) {
  const lang = useUiLang();
  return (
    <p
      role="note"
      data-testid="test-version-banner"
      className={`no-print flex items-start gap-2 rounded-xl border border-amber-500/50 bg-amber-400/15 px-3 py-2 text-sm font-medium text-ink ${className}`}
    >
      <FlaskConical aria-hidden className="mt-0.5 size-4 shrink-0" />
      <span>{ttv("tv.banner", lang)}</span>
    </p>
  );
}

function acknowledged(): boolean {
  try {
    return window.localStorage.getItem(TEST_NOTICE_KEY) === "1";
  } catch {
    return false; // storage blocked: show it each time rather than never
  }
}

/** The first screen after sign-in, before anything else, until the person taps "I understand". Cleared at sign-out. */
export function TestVersionFirstRun({ onDone }: { onDone: () => void }) {
  const lang = useUiLang();
  const accept = () => {
    try {
      window.localStorage.setItem(TEST_NOTICE_KEY, "1");
    } catch {
      /* blocked storage: it will show again next time */
    }
    onDone();
  };
  return (
    <main id="main" className="flex min-h-dvh items-center px-5" data-testid="test-version-first-run">
      <div className="mx-auto w-full max-w-md space-y-6 text-center">
        <FlaskConical aria-hidden className="mx-auto size-10 text-primary" />
        <h1 className="serif-title text-3xl">{ttv("tv.title", lang)}</h1>
        <p className="text-lg leading-relaxed">{ttv("tv.body", lang)}</p>
        <Button size="lg" className="h-12 w-full rounded-full text-base" onClick={accept}>
          {ttv("tv.ok", lang)}
        </Button>
      </div>
    </main>
  );
}

/** `null` while unknown (first paint), then whether the first-run notice has been accepted on this device. */
export function useTestNoticeAccepted(): [boolean | null, () => void] {
  const [accepted, setAccepted] = useState<boolean | null>(null);
  useEffect(() => setAccepted(acknowledged()), []);
  return [accepted, () => setAccepted(true)];
}
