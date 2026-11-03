"use client";

import { useId, useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { MIN_NEW_PASSWORD_CHARS, validateSignUp, type SignUpErrors } from "@/lib/auth/credentials";
import { useAuth } from "./auth-context";
import { EmailCodeForm } from "./email-code-form";
import { resendSignUpCode, verifySignUpCode } from "./password-auth";
import { supabase } from "./supabase";
import { t } from "@/i18n";

/**
 * Create an account with email and password. Needs the consent box to be ticked on the page first (the same notice
 * as for Google). Shown only with the real sign-in service. Like sign-in, the password stays in this component's
 * state until the form is sent and is cleared after a failure.
 */
export function PasswordSignUpForm({ consentGiven }: { consentGiven: boolean }) {
  const { mode, signUpWithPassword, confirmSignUpCode, resendSignUpCode } = useAuth();
  const ids = { email: useId(), password: useId(), hint: useId(), emailErr: useId(), passwordErr: useId() };
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [reveal, setReveal] = useState(false);
  const [fields, setFields] = useState<SignUpErrors>({});
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [sentTo, setSentTo] = useState<string | null>(null);

  if (mode !== "supabase") return null;

  if (sentTo) {
    return (
      <EmailCodeForm
        email={sentTo}
        heading={t("auth.checkEmail")}
        submitLabel={t("auth.confirmMy")}
        verify={(code) => confirmSignUpCode(sentTo, code)}
        resend={() => resendSignUpCode(sentTo)}
      />
    );
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    const invalid = validateSignUp(email, password, consentGiven);
    setFields(invalid);
    setMessage(null);
    if (invalid.email || invalid.password || invalid.consent) return;
    setBusy(true);
    const result = await signUpWithPassword(email, password, consentGiven);
    setBusy(false);
    if (result.ok) {
      setPassword("");
      // Confirming the code signs the person in and the page leaves for /home by itself. With confirmation switched
      // off the session already exists and there is no code screen.
      if (result.needsConfirmation) setSentTo(email.trim());
      return;
    }
    setFields(result.fields ?? {});
    setMessage(result.message);
    setPassword("");
  };

  return (
    <form onSubmit={submit} noValidate aria-label={t("auth.createWithEmail")} className="space-y-4 text-left">
      <div className="space-y-2">
        <Label htmlFor={ids.email}>{t("auth.email")}</Label>
        <Input
          id={ids.email}
          type="email"
          name="email"
          autoComplete="username"
          inputMode="email"
          autoCapitalize="none"
          spellCheck={false}
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          aria-invalid={fields.email ? true : undefined}
          aria-describedby={fields.email ? ids.emailErr : undefined}
          className="h-12 rounded-xl bg-card px-4 text-base"
        />
        {fields.email && <p id={ids.emailErr} className="text-sm font-medium text-destructive">{fields.email}</p>}
      </div>
      <div className="space-y-2">
        <Label htmlFor={ids.password}>{t("auth.choosePassword")}</Label>
        <div className="relative">
          <Input
            id={ids.password}
            type={reveal ? "text" : "password"}
            name="new-password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            aria-invalid={fields.password ? true : undefined}
            aria-describedby={`${ids.hint}${fields.password ? ` ${ids.passwordErr}` : ""}`}
            className="h-12 rounded-xl bg-card px-4 pr-12 text-base"
          />
          <button type="button" onClick={() => setReveal((value) => !value)} aria-pressed={reveal} aria-label={reveal ? t("auth.hidePw") : t("auth.showPw")} className="absolute inset-y-0 right-0 grid w-12 place-items-center rounded-r-xl text-muted-foreground hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring">
            {reveal ? <EyeOff aria-hidden className="size-5" /> : <Eye aria-hidden className="size-5" />}
          </button>
        </div>
        <p id={ids.hint} className="text-sm text-muted-foreground">{t("auth.atLeast", { n: MIN_NEW_PASSWORD_CHARS })}</p>
        {fields.password && <p id={ids.passwordErr} className="text-sm font-medium text-destructive">{fields.password}</p>}
      </div>
      {fields.consent && <p role="alert" className="text-sm font-medium text-destructive">{t("auth.tickFirst")} {fields.consent}</p>}
      {message && <p role="alert" className="rounded-xl bg-urgent-soft px-4 py-3 text-sm font-medium">{message}</p>}
      <Button type="submit" size="lg" className="h-14 w-full rounded-2xl text-base" disabled={busy || !consentGiven}>
        {busy ? t("auth.creating") : t("auth.createSpace")}
      </Button>
    </form>
  );
}
