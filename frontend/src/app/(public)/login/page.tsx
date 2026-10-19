"use client";

import { useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { WakeBackend } from "@/components/layout/wake-backend";
import { LogoMark } from "@/components/layout/logo";
import { BRAND } from "@/config/brand";
import { useUiLang } from "@/features/family/language";
import { betaNotice } from "@/i18n/beta-text";
import { useAuth } from "@/features/auth/auth-context";
import { GoogleSignInButton } from "@/features/auth/google-sign-in";
import { PasswordSignInForm } from "@/features/auth/password-sign-in";

/** One flat, pastel screen: the name, Google, email, and a way to create an account. It never scrolls. */
export default function LoginPage() {
  const router = useRouter();
  const { status, mode } = useAuth();
  const lang = useUiLang();
  useEffect(() => {
    if (status === "authed") router.replace("/home");
  }, [status, router]);

  return (
    <div className="fixed inset-0 z-50 grid place-items-center overflow-y-auto bg-[#eef0fb] px-5 text-[#1f2340] dark:bg-[#1c1f33] dark:text-[#e8e9f5]">
      <WakeBackend />
      <title>{`Sign in · ${BRAND.name}`}</title>
      <div className="flex w-full max-w-sm flex-col items-center gap-6 rounded-3xl bg-[#f8f4ff] p-8 text-center dark:bg-[#262a44]">
        <LogoMark className="size-12" />
        <h1 className="text-3xl">{BRAND.name}</h1>
        <div className="w-full space-y-3">
          <GoogleSignInButton />
          {mode === "supabase" && (
            <>
              <div role="separator" className="flex items-center gap-3 text-xs opacity-70">
                <span aria-hidden className="h-px flex-1 bg-current opacity-30" />
                or
                <span aria-hidden className="h-px flex-1 bg-current opacity-30" />
              </div>
              <PasswordSignInForm />
            </>
          )}
        </div>
        <p className="text-xs opacity-75" data-testid="beta-notice">{betaNotice(lang)}</p>
        <p className="text-sm opacity-80">
          New here?{" "}
          <Link href="/signup" className="font-medium underline underline-offset-4">Create an account</Link>
        </p>
      </div>
    </div>
  );
}
