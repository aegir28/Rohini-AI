"use client";

import { useId, useState } from "react";
import Link from "next/link";
import { Eye, EyeOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { validateCredentials, type CredentialErrors } from "@/lib/auth/credentials";
import { useAuth } from "./auth-context";

/**
 * Email and password, next to "Continue with Google". Shown only when the real sign-in service is configured: the
 * prototype's mock mode has no accounts. The password lives in this component's state until the form is sent and is
 * cleared after a failed attempt; it is never stored, logged or put in a URL.
 */
export function PasswordSignInForm() {
  const { mode, signInWithPassword } = useAuth();
  const lang = useUiLang();
  const ids = { email: useId(), password: useId(), emailErr: useId(), passwordErr: useId(), formErr: useId() };
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [reveal, setReveal] = useState(false);
  const [fields, setFields] = useState<CredentialErrors>({});
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (mode !== "supabase") return null;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    const invalid = validateCredentials(email, password);
    setFields(invalid);
    setMessage(null);
    if (invalid.email || invalid.password) return;
    setBusy(true);
    const result = await signInWithPassword(email, password);
    setBusy(false);
    if (!result.ok) {
      setFields(result.fields ?? {});
      setMessage(result.message);
      setPassword("");
    }
    // On success the auth provider updates and the page leaves for /home by itself.
  };

  return (
    <form onSubmit={submit} noValidate aria-label={ta("auth.emailForm", {}, lang)} className="space-y-4 text-left">
      <div className="space-y-2">
        <Label htmlFor={ids.email}>{ta("auth.emailLabel", {}, lang)}</Label>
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
        <Label htmlFor={ids.password}>{ta("auth.passwordLabel", {}, lang)}</Label>
        <div className="relative">
          <Input
            id={ids.password}
            type={reveal ? "text" : "password"}
            name="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            aria-invalid={fields.password ? true : undefined}
            aria-describedby={fields.password ? ids.passwordErr : undefined}
            className="h-12 rounded-xl bg-card px-4 pr-12 text-base"
          />
          <button
            type="button"
            onClick={() => setReveal((v) => !v)}
            aria-pressed={reveal}
            aria-label={reveal ? ta("auth.hide", {}, lang) : ta("auth.show", {}, lang)}
            className="absolute inset-y-0 right-0 grid w-12 place-items-center rounded-r-xl text-muted-foreground hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
          >
            {reveal ? <EyeOff aria-hidden className="size-5" /> : <Eye aria-hidden className="size-5" />}
          </button>
        </div>
        {fields.password && <p id={ids.passwordErr} className="text-sm font-medium text-destructive">{fields.password}</p>}
      </div>
      {message && <p id={ids.formErr} role="alert" className="rounded-xl bg-urgent-soft px-4 py-3 text-sm font-medium">{message}</p>}
      <div className="flex items-center justify-between gap-4">
        <Link href="/reset-password" className="inline-flex min-h-12 items-center text-base font-medium text-primary underline underline-offset-4">{ta("auth.forgot", {}, lang)}</Link>
        <Button type="submit" size="lg" className="h-12 flex-1 rounded-full text-base" disabled={busy}>
          {busy ? ta("auth.signingIn", {}, lang) : ta("auth.signIn", {}, lang)}
        </Button>
      </div>
    </form>
  );
}
