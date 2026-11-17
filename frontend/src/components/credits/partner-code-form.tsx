"use client";

import { useState } from "react";
import type { Lang } from "@/domain/case-report";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";
import { tcr } from "@/i18n/credits-text";

/**
 * "Have a partner code?": a hospital or clinic hands a patient a short code, worth a few extra free reports.
 * Collapsed by default so it never crowds the buy screen; an account may redeem at most one code, ever.
 */
export function PartnerCodeForm({ lang }: { lang: Lang }) {
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ text: string; ok: boolean } | null>(null);

  const apply = async () => {
    const trimmed = code.trim();
    if (!trimmed) return;
    setBusy(true);
    setMessage(null);
    try {
      const result = await api.redeemPartnerCode(trimmed);
      setMessage({
        text: tcr("partner.success", { bonus: result.bonusCredits, label: result.label, balance: result.balance }, lang),
        ok: true,
      });
      setCode("");
    } catch (e) {
      const code2 = e instanceof ApiError ? e.code : e instanceof Error ? e.message : "";
      const text = code2 === "PARTNER_CODE_ALREADY_USED" ? tcr("partner.alreadyUsed", {}, lang) : tcr("partner.invalid", {}, lang);
      setMessage({ text, ok: false });
    } finally {
      setBusy(false);
    }
  };

  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)} className="px-5 text-sm text-foreground underline underline-offset-4">
        {tcr("partner.link", {}, lang)}
      </button>
    );
  }

  return (
    <div className="space-y-2 px-5" data-testid="partner-code-form">
      <div className="flex gap-2">
        <Input
          value={code}
          onChange={(e) => setCode(e.target.value)}
          placeholder={tcr("partner.placeholder", {}, lang)}
          disabled={busy || message?.ok === true}
          maxLength={24}
        />
        <Button onClick={() => void apply()} disabled={busy || !code.trim() || message?.ok === true}>
          {busy ? tcr("partner.applying", {}, lang) : tcr("partner.apply", {}, lang)}
        </Button>
      </div>
      {message && (
        <p role={message.ok ? "status" : "alert"} className={message.ok ? "text-sm text-ok" : "text-sm text-destructive"}>
          {message.text}
        </p>
      )}
    </div>
  );
}
