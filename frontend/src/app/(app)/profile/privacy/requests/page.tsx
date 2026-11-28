"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { HistoryBack } from "@/components/layout/history-back";
import { PageHeader } from "@/components/layout/page-header";
import { TicketForm } from "@/components/privacy/ticket-form";
import { useUiLang } from "@/features/family/language";
import { api } from "@/lib/api";
import { useQuery } from "@/lib/use-query";
import { tdr } from "@/i18n/data-rights-text";

/** The person's own requests (wrong report, correction, privacy concern) with a visible status, and the form to send one. */
export default function RequestsPage() {
  const lang = useUiLang();
  const tickets = useQuery("my-support-tickets", () => api.listMySupportTickets());
  const [open, setOpen] = useState(false);

  return (
    <div className="mx-auto max-w-lg space-y-6" data-testid="requests-page">
      <HistoryBack fallback="/profile/privacy" />
      <PageHeader title={tdr("dr.req.title", {}, lang)} description={tdr("dr.req.intro", {}, lang)} />

      {!open ? (
        <Button type="button" size="lg" className="min-h-12 w-full" onClick={() => setOpen(true)} data-testid="new-request">
          {tdr("dr.req.new", {}, lang)}
        </Button>
      ) : (
        <TicketForm kinds={["privacy_concern", "correction", "other"]} lang={lang} onSent={() => tickets.reload()} />
      )}

      {tickets.status === "error" && <p role="alert" className="text-sm text-destructive">{tdr("dr.req.loadFailed", {}, lang)}</p>}
      {tickets.status === "success" && (tickets.data?.length ?? 0) === 0 && <p className="text-muted-foreground">{tdr("dr.req.empty", {}, lang)}</p>}
      <ul className="space-y-3" data-testid="ticket-list">
        {(tickets.data ?? []).map((tk) => (
          <li key={tk.id} className="space-y-1.5 rounded-2xl border bg-card p-4">
            <div className="flex items-center justify-between gap-3">
              <span className="font-medium">{tdr(`dr.kind.${tk.kind}`, {}, lang)}</span>
              <span className="rounded-full bg-secondary px-3 py-1 text-sm" data-testid="ticket-status">{tdr(`dr.status.${tk.status}`, {}, lang)}</span>
            </div>
            <p className="break-words text-sm text-muted-foreground">{tk.message}</p>
            <p className="text-xs text-muted-foreground">{new Date(tk.createdAt).toLocaleDateString(lang === "hi" ? "hi-IN" : "en-IN")}</p>
            {tk.resolution && (
              <p className="text-sm"><span className="font-medium">{tdr("dr.req.reply", {}, lang)}: </span>{tk.resolution}</p>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
