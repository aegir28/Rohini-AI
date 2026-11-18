"use client";

import { useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { WakeBackend } from "@/components/layout/wake-backend";
import { LogoFull } from "@/components/layout/logo";
import { BRAND } from "@/config/brand";
import { useAuth } from "@/features/auth/auth-context";
import { AuthTabs } from "@/features/auth/auth-tabs";
import { GoogleSignInButton } from "@/features/auth/google-sign-in";
import { PasswordSignInForm } from "@/features/auth/password-sign-in";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { tap } from "@/i18n/appointments-text";

/** Welcome to Rohini AI: Google first, email as the second choice, the Terms and Privacy links under the buttons. */
export default function LoginPage() {
  const router = useRouter();
  const { status, mode } = useAuth();
  const lang = useUiLang();
  useEffect(() => {
    if (status === "authed") router.replace("/home");
  }, [status, router]);

  const link = "font-medium text-primary underline underline-offset-4";
  const terms = ta("auth.terms", { terms: "\u0000t", privacy: "\u0000p" }, lang).split("\u0000");

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-background text-foreground">
      <WakeBackend />
      <title>{`${ta("auth.signIn", {}, lang)} · ${BRAND.name}`}</title>
      <div className="mx-auto flex min-h-dvh pt-14 w-full max-w-sm flex-col justify-center gap-6 px-5 pb-8">
        {/* The full logo carries its own line, "Help your doctor help you". */}
        <h1 className="m-0 p-0">
          <LogoFull className="mx-auto max-w-xs" />
        </h1>
        <AuthTabs current="login" />
        <div className="w-full space-y-4">
          <GoogleSignInButton />
          {mode === "supabase" && (
            <>
              <div role="separator" className="flex items-center gap-3 text-sm text-muted-foreground">
                <span aria-hidden className="h-px flex-1 bg-border" />
                {ta("auth.or", {}, lang)}
                <span aria-hidden className="h-px flex-1 bg-border" />
              </div>
              <PasswordSignInForm />
            </>
          )}
        </div>
        <p className="text-sm text-muted-foreground" data-testid="clinic-hint">{tap("apply.loginHint", {}, lang)}</p>
        <p className="text-sm text-muted-foreground" data-testid="legal-line">
          {terms.map((part, i) =>
            part.startsWith("t") && i > 0 ? (
              <span key={i}><Link href="/terms" className={link}>{ta("auth.termsWord", {}, lang)}</Link>{part.slice(1)}</span>
            ) : part.startsWith("p") && i > 0 ? (
              <span key={i}><Link href="/privacy" className={link}>{ta("auth.privacyWord", {}, lang)}</Link>{part.slice(1)}</span>
            ) : (
              <span key={i}>{part}</span>
            ),
          )}
        </p>
      </div>
    </div>
  );
}
