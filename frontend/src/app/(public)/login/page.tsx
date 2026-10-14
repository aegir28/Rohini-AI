"use client";

import { useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { WakeBackend } from "@/components/layout/wake-backend";
import { LogoMark } from "@/components/layout/logo";
import { BRAND } from "@/config/brand";
import { useAuth } from "@/features/auth/auth-context";
import { GoogleSignInButton } from "@/features/auth/google-sign-in";
import { PasswordSignInForm } from "@/features/auth/password-sign-in";

export default function LoginPage() {
  const router = useRouter();
  const { status, mode } = useAuth();
  useEffect(() => {
    if (status === "authed") router.replace("/home");
  }, [status, router]);

  return (
    <div className="surface mx-auto my-10 flex max-w-md flex-col items-center justify-center gap-8 px-6 py-12 text-center sm:my-16 sm:px-10">
      <WakeBackend />
      <title>{`Sign in · ${BRAND.name}`}</title>
      <LogoMark className="size-14" />
      <div className="space-y-3">
        <h1 className="text-4xl">Welcome to {BRAND.name}</h1>
        <p className="text-lg text-muted-foreground">Understand your medical case before your next doctor visit.</p>
      </div>
      <div className="w-full space-y-4">
        <GoogleSignInButton />
        {mode === "supabase" && (
          <>
            <div role="separator" className="flex items-center gap-3 text-sm text-muted-foreground">
              <span aria-hidden className="h-px flex-1 bg-border" />
              or sign in with email
              <span aria-hidden className="h-px flex-1 bg-border" />
            </div>
            <PasswordSignInForm />
          </>
        )}
        <p className="text-sm text-muted-foreground">
          New here?{" "}
          <Link href="/signup" className="font-medium text-primary underline underline-offset-4">Create your space</Link>
        </p>
      </div>
    </div>
  );
}
