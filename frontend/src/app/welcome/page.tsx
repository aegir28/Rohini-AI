"use client";

import { useEffect, useId, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight } from "lucide-react";
import { LogoMark } from "@/components/layout/logo";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { BRAND } from "@/config/brand";
import { SafetyButton } from "@/components/app/safety-sheet";
import { useAuth } from "@/features/auth/auth-context";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { tp } from "@/i18n/profile-text";

/** Onboarding for people who signed in but have not yet given consent. */
export default function WelcomePage() {
  const router = useRouter();
  const { status, user, acceptConsent } = useAuth();
  const id = useId();
  const [consent, setConsent] = useState(false);
  const lang = useUiLang();

  useEffect(() => {
    if (status === "anon") router.replace("/login");
    if (status === "authed") router.replace("/home");
  }, [status, user, router]);

  return (
    <main id="main" className="mx-auto flex min-h-[80dvh] max-w-md flex-col items-center justify-center gap-8 px-5 py-12 text-center">
      <title>{`Welcome · ${BRAND.name}`}</title>
      <div className="flex w-full justify-end"><SafetyButton /></div>
      <LogoMark className="size-14" />
      <div className="space-y-3">
        <h1 className="serif-title text-3xl">{ta("auth.oneThing", {}, lang)}{user ? `, ${user.displayName.split(" ")[0]}` : ""}</h1>
        <p className="text-lg text-muted-foreground">{ta("auth.confirmFirst", {}, lang)}</p>
      </div>
      <div className="flex items-start gap-3 rounded-xl bg-card-raised p-4 text-left">
        <Checkbox id={id} checked={consent} onCheckedChange={(v) => setConsent(v === true)} className="mt-1" />
        <Label htmlFor={id} className="block text-base font-normal leading-relaxed">{tp("profile.consent", {}, lang)}</Label>
      </div>
      <Button
        size="lg" className="h-12 w-full rounded-full text-base" disabled={!consent}
        onClick={() => { acceptConsent(); router.push("/home"); }}
      >
        {tp("profile.continue", {}, lang)} <ArrowRight aria-hidden data-icon="inline-end" />
      </Button>
    </main>
  );
}
