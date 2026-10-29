"use client";

import { useId, useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { MIN_NEW_PASSWORD_CHARS, validateNewPassword } from "@/lib/auth/credentials";
import { EmailCodeForm } from "./email-code-form";
import { requestPasswordReset, updatePassword, verifyRecoveryCode } from "./password-auth";
import { supabase } from "./supabase";

type Step = "email" | "code" | "password" | "done";

/**
 * Forgot password, entirely inside the app: ask for a code, type the code, choose a new password (12 or more
 * characters). No link is emailed and no website is opened.
 */
export function PasswordRecoveryFlow({ onDone }: { onDone: () => void }) {
  const emailId = useId();
  const passwordId = useId();
  const confirmId = useId();
  const [step, setStep] = useState<Step>("email");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [reveal, setReveal] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const sendCode = async (event: React.FormEvent) => {
    event.preventDefault();
    if (busy || !email.trim()) return;
    setBusy(true);
    setMessage(null);
    await requestPasswordReset(supabase(), email);
    setBusy(false);
    setStep("code");
  };

  const choosePassword = async (event: React.FormEvent) => {
    event.preventDefault();
    if (busy) return;
    const problem = validateNewPassword(password, confirm);
    setMessage(problem);
    if (problem) return;
    setBusy(true);
    const result = await updatePassword(supabase(), password);
    setBusy(false);
    setPassword("");
    setConfirm("");
    if (!result.ok) {
      setMessage(result.message);
      return;
    }
    setStep("done");
    window.setTimeout(onDone, 900);
  };

  if (step === "code") {
    return (
      <EmailCodeForm
        email={email.trim()}
        heading="Check your email"
        submitLabel="Continue"
        verify={async (code) => {
          const result = await verifyRecoveryCode(supabase(), email, code);
          if (result.ok) setStep("password");
          return result;
        }}
        resend={async () => {
          await requestPasswordReset(supabase(), email);
          return { ok: true };
        }}
      />
    );
  }

  if (step === "password") {
    return (
      <form onSubmit={choosePassword} noValidate aria-label="Choose a new password" className="space-y-4 text-left">
        {[
          { id: passwordId, label: "New password", value: password, set: setPassword },
          { id: confirmId, label: "Type it again", value: confirm, set: setConfirm },
        ].map((field) => (
          <div key={field.id} className="space-y-2">
            <Label htmlFor={field.id}>{field.label}</Label>
            <div className="relative">
              <Input id={field.id} type={reveal ? "text" : "password"} value={field.value} onChange={(event) => field.set(event.target.value)} autoComplete="new-password" className="h-12 rounded-xl bg-card px-4 pr-12 text-base" />
              <button type="button" onClick={() => setReveal((value) => !value)} aria-pressed={reveal} aria-label={reveal ? "Hide password" : "Show password"} className="absolute inset-y-0 right-0 grid w-12 place-items-center rounded-r-xl text-muted-foreground focus-visible:outline-2 focus-visible:outline-ring">
                {reveal ? <EyeOff aria-hidden className="size-5" /> : <Eye aria-hidden className="size-5" />}
              </button>
            </div>
          </div>
        ))}
        <p className="text-sm text-muted-foreground">At least {MIN_NEW_PASSWORD_CHARS} characters. A passphrase works well.</p>
        {message && <p role="alert" className="rounded-xl bg-urgent-soft px-4 py-3 text-sm font-medium">{message}</p>}
        <Button type="submit" size="lg" className="h-14 w-full rounded-2xl text-base" disabled={busy}>
          {busy ? "Saving…" : "Set new password"}
        </Button>
      </form>
    );
  }

  if (step === "done") {
    return <p role="status" className="w-full rounded-xl bg-secondary/60 px-4 py-3 font-medium">Password updated. Taking you to your space…</p>;
  }

  return (
    <form onSubmit={sendCode} noValidate className="space-y-4 text-left" aria-label="Reset your password">
      <div className="space-y-2">
        <Label htmlFor={emailId}>Email</Label>
        <Input id={emailId} type="email" autoComplete="email" inputMode="email" autoCapitalize="none" spellCheck={false} value={email} onChange={(event) => setEmail(event.target.value)} className="h-12 rounded-xl bg-card px-4 text-base" />
      </div>
      <Button type="submit" size="lg" className="h-14 w-full rounded-2xl text-base" disabled={busy || !email.trim()}>
        {busy ? "Sending…" : "Send me a code"}
      </Button>
    </form>
  );
}
