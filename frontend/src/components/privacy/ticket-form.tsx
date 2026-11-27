"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { Lang } from "@/domain/case-report";
import { api } from "@/lib/api";
import { ApiError } from "@/lib/api/http";
import type { TicketKind } from "@/lib/api/http/data-rights";
import { invalidateQueries } from "@/lib/use-query";
import { tdr } from "@/i18n/data-rights-text";

/** One short form for a privacy concern, a correction request or a wrong report. The text is the person's own words. */
export function TicketForm({
  kinds,
  caseId,
  lang,
  sentKey = "dr.req.sent",
  onSent,
}: {
  kinds: TicketKind[];
  caseId?: string;
  lang: Lang;
  sentKey?: string;
  onSent?: () => void;
}) {
  const [kind, setKind] = useState<TicketKind>(kinds[0]);
  const [message, setMessage] = useState("");
  const [state, setState] = useState<"idle" | "busy" | "sent" | "failed" | "limit">("idle");

  const send = async () => {
    setState("busy");
    try {
      await api.createSupportTicket({ kind, caseId, message: message.trim() });
      setMessage("");
      setState("sent");
      invalidateQueries();
      onSent?.();
    } catch (e) {
      setState(e instanceof ApiError && e.status === 429 ? "limit" : "failed");
    }
  };

  return (
    <div className="space-y-4" data-testid="ticket-form">
      {kinds.length > 1 && (
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium">{tdr("dr.req.kind", {}, lang)}</legend>
          <div className="flex flex-wrap gap-2">
            {kinds.map((k) => (
              <button
                key={k}
                type="button"
                role="radio"
                aria-checked={kind === k}
                onClick={() => setKind(k)}
                className={
                  "min-h-12 rounded-full border px-4 text-base " +
                  (kind === k ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-card-raised")
                }
              >
                {tdr(`dr.kind.${k}`, {}, lang)}
              </button>
            ))}
          </div>
        </fieldset>
      )}
      <div className="space-y-1.5">
        <Label htmlFor="ticket-message">{tdr("dr.req.message", {}, lang)}</Label>
        <Textarea
          id="ticket-message"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          maxLength={2000}
          rows={4}
          aria-describedby="ticket-hint"
        />
        <p id="ticket-hint" className="text-sm text-muted-foreground">{tdr("dr.req.hint", {}, lang)}</p>
      </div>
      {state === "sent" && <p role="status" className="text-sm font-medium">{tdr(sentKey, {}, lang)}</p>}
      {state === "limit" && <p role="alert" className="text-sm text-destructive">{tdr("dr.req.limit", {}, lang)}</p>}
      {state === "failed" && <p role="alert" className="text-sm text-destructive">{tdr("dr.req.failed", {}, lang)}</p>}
      <Button type="button" size="lg" className="min-h-12 w-full" disabled={state === "busy" || message.trim().length < 3} onClick={send}>
        {tdr(state === "busy" ? "dr.req.sending" : "dr.req.send", {}, lang)}
      </Button>
    </div>
  );
}
