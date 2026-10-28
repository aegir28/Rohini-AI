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

export default function SignupPage() {
  const router = useRouter();
  const { status, mode } = useAuth();
  const consentId = useId();
  const [consent, setConsent] = useState(false);
  useEffect(() => {
    if (status === "authed") router.replace("/home");
  }, [status, router]);

  return (
    <div className={cn(
      "flex flex-col items-center justify-center text-center",
      IS_APP
        ? "fixed inset-0 z-50 overflow-y-auto bg-background px-5 py-6"
        : "surface mx-auto my-10 max-w-md gap-8 px-6 py-12 sm:my-16 sm:px-10",
    )}>
      <div className={cn("flex w-full max-w-md flex-col items-center", IS_APP ? "gap-5" : "gap-8")}>
      <title>{`Get started · ${BRAND.name}`}</title>
      <LogoMark className="size-14" />
      <div className="space-y-3">
        <h1 className={IS_APP ? "text-3xl" : "text-4xl"}>Create your space</h1>
        <p className="text-lg text-muted-foreground"><>One tap with Google{mode === "supabase" ? ", or an email and password" : ""}.</></p>
      </div>

      <div className="w-full space-y-5 text-left">
        <div className="flex items-start gap-3 rounded-2xl bg-secondary/60 p-4">
          <Checkbox id={consentId} checked={consent} onCheckedChange={(v) => setConsent(v === true)} className="mt-1" />
          <Label htmlFor={consentId} className="block text-sm font-normal leading-relaxed">
            I understand {BRAND.name} helps me prepare for a conversation with a doctor and is <strong>not medical advice</strong>{" "}
            or a substitute for one. I will call 112 or 108 in an emergency. I have read the{" "}
            <Link href="/privacy" className="font-medium text-primary underline underline-offset-4">privacy notice</Link> and the{" "}
            <Link href="/terms" className="font-medium text-primary underline underline-offset-4">terms of use</Link>.
          </Label>
        </div>
        <GoogleSignInButton consentGiven={consent} disabled={!consent} />
        {!consent && <p className="text-center text-sm text-muted-foreground">Tick the box above to continue.</p>}
        {mode === "supabase" && (
          <>
            {(
              <div role="separator" className="flex items-center gap-3 text-sm text-muted-foreground">
                <span aria-hidden className="h-px flex-1 bg-border" />
                or use an email
                <span aria-hidden className="h-px flex-1 bg-border" />
              </div>
            )}
            <PasswordSignUpForm consentGiven={consent} />
          </>
        )}
      </div>

      <p className="text-sm text-muted-foreground">
        Already have a space?{" "}
        <Link href="/login" className="font-medium text-primary underline underline-offset-4">Sign in</Link>
      </p>
      </div>
    </div>
  );
}
