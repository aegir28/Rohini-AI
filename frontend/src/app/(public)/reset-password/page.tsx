"use client";

import { useEffect, useId, useState } from "react";
import { useRouter } from "next/navigation";
import { Eye, EyeOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LogoMark } from "@/components/layout/logo";
import { BRAND } from "@/config/brand";
import { AUTH_MODE, supabase } from "@/features/auth/supabase";
import { updatePassword } from "@/features/auth/password-auth";
import { PasswordRecoveryForm } from "@/features/auth/password-recovery";

const MIN_PASSWORD_LENGTH = 8;

export default function ResetPasswordPage() {
  const router = useRouter();
  const passwordId = useId();
  const confirmId = useId();
  const [ready, setReady] = useState(false);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [reveal, setReveal] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (AUTH_MODE !== "supabase") return;
    let active = true;
    let client: ReturnType<typeof supabase>;
    try {
      client = supabase();
    } catch {
      return;
    }
    const check = async () => {
      const { data } = await client.auth.getSession();
      if (active) setReady(Boolean(data.session));
    };
    void check();
    const { data } = client.auth.onAuthStateChange((event, session) => {
      if (active && event === "PASSWORD_RECOVERY") setReady(Boolean(session));
    });
    return () => { active = false; data.subscription.unsubscribe(); };
  }, []);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (busy) return;
    if (password.length < MIN_PASSWORD_LENGTH) { setMessage(`Password must be at least ${MIN_PASSWORD_LENGTH} characters`); return; }
    if (password !== confirm) { setMessage("Passwords don't match"); return; }
    setBusy(true);
    const result = await updatePassword(supabase(), password);
    setBusy(false);
    if (!result.ok) { setMessage(result.message); return; }
    setSuccess(true);
    window.setTimeout(() => router.replace("/home"), 900);
  };

  return (
    <div className="surface mx-auto my-10 flex max-w-md flex-col items-center justify-center gap-8 px-6 py-12 text-center sm:my-16 sm:px-10">
      <LogoMark className="size-14" />
      <div className="space-y-3"><h1 className="text-4xl">Reset your password</h1><p className="text-lg text-muted-foreground">{ready ? "Choose a new password for your space." : "This reset link has expired or is invalid."}</p></div>
      {AUTH_MODE !== "supabase" ? (
        <p role="status" className="w-full rounded-xl bg-secondary/60 px-4 py-3 text-sm font-medium">Password reset is available on the live site.</p>
      ) : ready && !success ? (
        <form onSubmit={submit} noValidate className="w-full space-y-4 text-left">
          {[{ id: passwordId, label: "New password", value: password, set: setPassword }, { id: confirmId, label: "Confirm password", value: confirm, set: setConfirm }].map((field) => (
            <div key={field.id} className="space-y-2"><Label htmlFor={field.id}>{field.label}</Label><div className="relative"><Input id={field.id} type={reveal ? "text" : "password"} value={field.value} onChange={(event) => field.set(event.target.value)} autoComplete="new-password" className="h-12 rounded-xl bg-card px-4 pr-12 text-base" /><button type="button" onClick={() => setReveal((value) => !value)} aria-label={reveal ? "Hide password" : "Show password"} className="absolute inset-y-0 right-0 grid w-12 place-items-center rounded-r-xl text-muted-foreground focus-visible:outline-2 focus-visible:outline-ring">{reveal ? <EyeOff aria-hidden className="size-5" /> : <Eye aria-hidden className="size-5" />}</button></div></div>
          ))}
          {message && <p role="alert" className="rounded-xl bg-urgent-soft px-4 py-3 text-sm font-medium">{message}</p>}
          <Button type="submit" size="lg" className="h-14 w-full rounded-2xl text-base" disabled={busy}>{busy ? "Updating…" : "Set new password"}</Button>
        </form>
      ) : success ? <p role="status" className="w-full rounded-xl bg-secondary/60 px-4 py-3 font-medium">Password updated. Taking you to your space…</p> : <div className="w-full space-y-4"><PasswordRecoveryForm />{message && <p className="text-left text-sm text-muted-foreground">Link expired — request a new one above.</p>}</div>}
      <title>{`Reset password · ${BRAND.name}`}</title>
    </div>
  );
}
