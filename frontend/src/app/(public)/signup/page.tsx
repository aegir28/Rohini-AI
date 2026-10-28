"use client";

import { useEffect, useId, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { cn } from "@/lib/utils";
import { LogoMark } from "@/components/layout/logo";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { IS_APP } from "@/lib/case-paths";
import { BRAND } from "@/config/brand";
import { useAuth } from "@/features/auth/auth-context";
import { GoogleSignInButton } from "@/features/auth/google-sign-in";
import { PasswordSignUpForm } from "@/features/auth/password-sign-up";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { tp } from "@/i18n/profile-text";

export default function SignupPage() {
  const router = useRouter();
  const { status, mode } = useAuth();
  const lang = useUiLang();
  const consentId = useId();
  const [consent, setConsent] = useState(false);
  useEffect(() => {
    if (status === "authed") router.replace("/home");
  }, [status, router]);

  const link = "font-medium text-primary underline underline-offset-4";
  const [before, between, after] = ta("auth.consentLinks", { privacy: "\u0000", terms: "\u0000" }, lang).split("\u0000");

  return (
    <div className={cn(
      "flex flex-col items-center justify-center text-center",
      IS_APP
        ? "fixed inset-0 z-50 overflow-y-auto bg-background px-5 py-6"
        : "surface mx-auto my-10 max-w-md gap-8 px-6 py-12 sm:my-16 sm:px-10",
    )}>
      <div className={cn("flex w-full max-w-md flex-col items-center", IS_APP ? "gap-5" : "gap-8")}>
      <title>{`${ta("auth.signupTitle", {}, lang)} · ${BRAND.name}`}</title>
      <LogoMark className="size-14" />
      <div className="space-y-3">
        <h1 className="text-3xl">{ta("auth.signupTitle", {}, lang)}</h1>
        <p className="text-lg text-muted-foreground">{mode === "supabase" ? ta("auth.signupSub", {}, lang) : ta("auth.google", {}, lang)}</p>
      </div>

      <div className="w-full space-y-5 text-left">
        <div className="flex items-start gap-3 rounded-xl bg-card-raised p-4">
          <Checkbox id={consentId} checked={consent} onCheckedChange={(v) => setConsent(v === true)} className="mt-1" />
          <Label htmlFor={consentId} className="block text-base font-normal leading-relaxed">
            {tp("profile.consent", {}, lang)}{" "}
            {before}
            <Link href="/privacy" className={link}>{ta("auth.privacyNotice", {}, lang)}</Link>
            {between}
            <Link href="/terms" className={link}>{ta("auth.termsOfUse", {}, lang)}</Link>
            {after}
          </Label>
        </div>
        <GoogleSignInButton consentGiven={consent} disabled={!consent} />
        {!consent && <p className="text-center text-sm text-muted-foreground">{ta("auth.tickConsent", {}, lang)}</p>}
        {mode === "supabase" && (
          <>
            {(
              <div role="separator" className="flex items-center gap-3 text-sm text-muted-foreground">
                <span aria-hidden className="h-px flex-1 bg-border" />
                {ta("auth.orEmail", {}, lang)}
                <span aria-hidden className="h-px flex-1 bg-border" />
              </div>
            )}
            <PasswordSignUpForm consentGiven={consent} />
          </>
        )}
      </div>

      <p className="text-base text-muted-foreground">
        {ta("auth.have", {}, lang)}{" "}
        <Link href="/login" className={cn(link, "inline-flex min-h-12 items-center")}>{ta("auth.signInWord", {}, lang)}</Link>
      </p>
      </div>
    </div>
  );
}
