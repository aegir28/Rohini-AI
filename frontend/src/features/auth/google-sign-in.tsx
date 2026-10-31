"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { useAuth } from "./auth-context";

/** A neutral "G" mark. The real flow will use Google's official button. */
function GMark() {
  return (
    <span aria-hidden className="grid size-6 place-items-center rounded-full border bg-white font-sans text-sm font-semibold text-[#4285F4]">G</span>
  );
}

const DEMO_ACCOUNT = { email: "demo@advisorai.test", displayName: "Demo User" };

/**
 * "Continue with Google". In mock mode it opens a simulated account chooser (no Google account is used). With
 * NEXT_PUBLIC_AUTH_MODE=supabase it starts the real Google sign-in through Supabase Auth.
 */
function GoogleSignInButtonInner({ consentGiven, disabled, label }: { consentGiven?: boolean; disabled?: boolean; label?: string }) {
  const router = useRouter();
  const { signIn, signInWithGoogle, mode } = useAuth();
  const lang = useUiLang();
  const [open, setOpen] = useState(false);

  const choose = () => {
    signIn(DEMO_ACCOUNT, consentGiven);
    setOpen(false);
    router.push("/home");
  };

  return (
    <>
      <Button type="button" variant="outline" size="lg" className="h-12 w-full gap-3 rounded-full bg-card text-base" disabled={disabled} onClick={() => (mode === "supabase" ? void signInWithGoogle({ consent: consentGiven }) : setOpen(true))}>
        <GMark /> {label ?? ta("auth.google", {}, lang)}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle className="font-heading text-xl">Choose an account</DialogTitle>
            <DialogDescription>
              Local test mode: no Google account is used and nothing is sent anywhere.
            </DialogDescription>
          </DialogHeader>
          <button
            type="button" onClick={choose}
            className="flex items-center gap-3 rounded-xl border bg-card p-3 text-left transition-colors hover:bg-secondary"
          >
            <span aria-hidden className="grid size-10 place-items-center rounded-full bg-secondary font-heading text-secondary-foreground">D</span>
            <span className="min-w-0 flex-1">
              <span className="block font-medium">{DEMO_ACCOUNT.displayName}</span>
              <span className="block truncate text-sm text-muted-foreground">{DEMO_ACCOUNT.email}</span>
            </span>
            <ChevronRight aria-hidden className="size-4 text-muted-foreground" />
          </button>
        </DialogContent>
      </Dialog>
    </>
  );
}

/** Shown in the website and in the phone app (the app signs in through the phone's browser: see google-auth.ts). */
export function GoogleSignInButton(props: { consentGiven?: boolean; disabled?: boolean; label?: string }) {
  return <GoogleSignInButtonInner {...props} />;
}
