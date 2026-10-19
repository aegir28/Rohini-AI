"use client";

import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { requestPasswordReset } from "./password-auth";
import { supabase } from "./supabase";

export function PasswordRecoveryForm() {
  const id = useId();
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (busy || !email.trim()) return;
    setBusy(true);
    setMessage(await requestPasswordReset(supabase(), email, window.location.origin));
    setBusy(false);
  };

  return (
    <form onSubmit={submit} noValidate className="space-y-4 text-left" aria-label="Reset your password">
      <div className="space-y-2">
        <Label htmlFor={id}>Email</Label>
        <Input id={id} type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required className="h-12 rounded-xl bg-card px-4 text-base" />
      </div>
      {message && <p role="status" className="rounded-xl bg-secondary/60 px-4 py-3 text-sm font-medium">{message}</p>}
      <Button type="submit" size="lg" className="h-14 w-full rounded-2xl text-base" disabled={busy || !email.trim()}>
        {busy ? "Sending…" : "Send reset link"}
      </Button>
    </form>
  );
}
