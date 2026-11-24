"use client";

import { useId, useState } from "react";
import { TestVersionBanner } from "@/components/app/test-version-notice";
import { SafetyButton } from "@/components/app/safety-sheet";
import { LogoMark } from "@/components/layout/logo";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import type { Person } from "@/domain/types";
import { useAuth } from "@/features/auth/auth-context";
import { familyChanged } from "@/features/family/hooks";
import { useUiLang } from "@/features/family/language";
import { tp } from "@/i18n/profile-text";
import { api } from "@/lib/api";
import { detailsFromPerson, detailsProblem, detailsToPatch, isComplete, type Details } from "@/lib/profile/details";
import { DetailsFields } from "./details-fields";

const PROBLEM_KEY = { age: "profile.needAge", months: "profile.needMonths", sex: "profile.needSex" } as const;

/**
 * The one short screen after the first sign-in: age and sex (pregnancy only where it applies) and, if it has not been
 * given yet, the consent tick, so there is only ever one screen. Shown again only to someone whose own details are still
 * missing; once saved it never appears. The details are saved on the owner's own entry, the same one the case form used.
 */
export function Onboarding({ self }: { self: Person | null }) {
  const { user, acceptConsent } = useAuth();
  const lang = useUiLang();
  const errId = useId();
  const consentId = useId();
  const needConsent = !user?.consentedAt;
  const needDetails = self !== null && !isComplete(self);
  const [details, setDetails] = useState<Details>(() => detailsFromPerson(self));
  const [consent, setConsent] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    if (needDetails) {
      const bad = detailsProblem(details);
      if (bad) return setProblem(tp(PROBLEM_KEY[bad], {}, lang));
    }
    if (needConsent && !consent) return setProblem(tp("profile.needConsent", {}, lang));
    setBusy(true);
    setProblem(null);
    try {
      if (needDetails && self) await api.updatePerson(self.id, detailsToPatch(details));
      if (needConsent) acceptConsent();
      familyChanged();
    } catch {
      setProblem(tp("profile.failed", {}, lang));
    } finally {
      setBusy(false);
    }
  };

  return (
    <main id="main" className="min-h-dvh px-5 pb-8" data-testid="onboarding">
      <div className="flex justify-end pt-1"><SafetyButton /></div>
      <div className="mx-auto w-full max-w-md space-y-6 pt-4">
        <div className="flex flex-col items-center gap-3 text-center">
          <LogoMark className="size-12" />
          <h1 className="serif-title text-3xl">{tp("profile.onboard.title", {}, lang)}</h1>
          {needDetails && <p className="text-base text-muted-foreground">{tp("profile.onboard.why", {}, lang)}</p>}
        </div>
        {needDetails && <DetailsFields value={details} onChange={setDetails} lang={lang} errorId={errId} />}
        <TestVersionBanner />
        {needConsent && (
          <div className="flex items-start gap-3 rounded-xl bg-card-raised p-4">
            <Checkbox id={consentId} checked={consent} onCheckedChange={(v) => setConsent(v === true)} className="mt-1" />
            <Label htmlFor={consentId} className="block text-base font-normal leading-relaxed">{tp("profile.consent", {}, lang)}</Label>
          </div>
        )}
        {problem && <p id={errId} role="alert" className="text-sm font-medium text-destructive">{problem}</p>}
        <Button size="lg" className="h-12 w-full rounded-full text-base" onClick={() => void submit()} disabled={busy}>
          {busy ? tp("profile.saving", {}, lang) : tp("profile.continue", {}, lang)}
        </Button>
      </div>
    </main>
  );
}
