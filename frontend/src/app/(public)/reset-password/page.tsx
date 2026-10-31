"use client";

import { useRouter } from "next/navigation";
import { LogoMark } from "@/components/layout/logo";
import { BRAND } from "@/config/brand";
import { PasswordRecoveryFlow } from "@/features/auth/password-recovery";
import { AUTH_MODE } from "@/features/auth/supabase";

export default function ResetPasswordPage() {
  const router = useRouter();
  return (
    <div className="surface mx-auto my-10 flex max-w-md flex-col items-center justify-center gap-8 px-6 py-12 text-center sm:my-16 sm:px-10">
      <title>{`Reset password · ${BRAND.name}`}</title>
      <LogoMark className="size-14" />
      <div className="space-y-3">
        <h1 className="text-4xl">Reset your password</h1>
        <p className="text-lg text-muted-foreground">We’ll email you a 6-digit code to type here.</p>
      </div>
      {AUTH_MODE !== "supabase" ? (
        <p role="status" className="w-full rounded-xl bg-secondary/60 px-4 py-3 text-sm font-medium">Password reset needs the real sign-in service, which this preview doesn’t use.</p>
      ) : (
        <div className="w-full">
          <PasswordRecoveryFlow onDone={() => router.replace("/home")} />
        </div>
      )}
    </div>
  );
}
