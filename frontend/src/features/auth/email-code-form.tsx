"use client";

import { useEffect, useId, useState } from "react";
import { MailCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { CODE_LENGTH, normalizeCode, RESEND_WAIT_SECONDS } from "@/lib/auth/credentials";
import { CODE_SENT_MESSAGE, type CodeResult } from "./password-auth";
import { t, tr } from "@/i18n";

/**
 * The screen where the 6-digit code from the email is typed. Used for confirming a new account and for resetting a
 * password, so the app never opens a website. "Send a new code" waits 60 seconds after every code that was sent. The
 * wording is calm: no error codes, and never the provider's own text.
 */
export function EmailCodeForm({
  email,
  heading = t("auth.checkEmail"),
  submitLabel = t("auth.confirm"),
  verify,
  resend,
}: {
  email: string;
  heading?: string;
  submitLabel?: string;
  verify: (code: string) => Promise<CodeResult>;
  resend: () => Promise<CodeResult>;
}) {
  const id = useId();
  const [code, setCode] = useState("");
  const [message, setMessage] = useState<{ text: string; kind: "error" | "info" } | null>(null);
  const [busy, setBusy] = useState(false);
  const [wait, setWait] = useState(RESEND_WAIT_SECONDS);

  const counting = wait > 0;
  useEffect(() => {
    if (!counting) return;
    const timer = window.setInterval(() => setWait((seconds) => Math.max(seconds - 1, 0)), 1000);
    return () => window.clearInterval(timer);
  }, [counting]);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setMessage(null);
    const result = await verify(code);
    setBusy(false);
    if (!result.ok) {
      setMessage({ text: result.message, kind: "error" });
      setCode("");
    }
  };

  const sendAgain = async () => {
    if (busy || wait > 0) return;
    setBusy(true);
    setMessage(null);
    const result = await resend();
    setBusy(false);
    if (result.ok) {
      setWait(RESEND_WAIT_SECONDS);
      setMessage({ text: tr(CODE_SENT_MESSAGE), kind: "info" });
    } else {
      setMessage({ text: result.message, kind: "error" });
    }
  };

  return (
    <form onSubmit={submit} noValidate aria-label={t("auth.enterCode")} className="space-y-4 text-left">
      <div className="space-y-2 rounded-2xl bg-secondary/60 p-5">
        <p className="flex items-center gap-2 font-heading text-xl">
          <MailCheck aria-hidden className="size-5 text-primary" /> {heading}
        </p>
        <p className="text-muted-foreground">
          {t("auth.sentCodeA", { n: CODE_LENGTH })} <span className="font-medium text-foreground">{email}</span>{t("auth.sentCodeB")}
        </p>
      </div>
      <div className="space-y-2">
        <Label htmlFor={id}>{t("auth.code")}</Label>
        <Input
          id={id}
          name="one-time-code"
          value={code}
          onChange={(event) => setCode(normalizeCode(event.target.value))}
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={CODE_LENGTH + 4}
          autoFocus
          className="h-14 rounded-xl bg-card px-4 text-center text-2xl tracking-[0.4em]"
        />
      </div>
      {message && (
        <p role={message.kind === "error" ? "alert" : "status"} className={message.kind === "error" ? "rounded-xl bg-urgent-soft px-4 py-3 text-sm font-medium" : "rounded-xl bg-secondary/60 px-4 py-3 text-sm font-medium"}>
          {message.text}
        </p>
      )}
      <Button type="submit" size="lg" className="h-14 w-full rounded-2xl text-base" disabled={busy || code.length !== CODE_LENGTH}>
        {busy ? t("auth.checking") : submitLabel}
      </Button>
      <Button type="button" variant="ghost" className="h-12 w-full rounded-2xl text-base" disabled={busy || wait > 0} onClick={() => void sendAgain()}>
        {wait > 0 ? t("auth.sendAgainIn", { n: wait }) : t("auth.sendAgain")}
      </Button>
    </form>
  );
}
