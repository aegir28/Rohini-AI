"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { AdminNav } from "@/components/layout/admin-nav";
import { PageIntro } from "@/components/layout/page-intro";
import { useIsAdmin } from "@/features/case/hooks";
import { useUiLang } from "@/features/family/language";
import { api } from "@/lib/api";
import type { AdminTicket, TicketStatus } from "@/lib/api/http/data-rights";
import { useQuery } from "@/lib/use-query";
import { tdr } from "@/i18n/data-rights-text";
import { t } from "@/i18n";

const STATUSES: TicketStatus[] = ["open", "in_review", "resolved", "closed"];

function Row({ ticket, onSaved }: { ticket: AdminTicket; onSaved: () => void }) {
  const lang = useUiLang();
  const [status, setStatus] = useState<TicketStatus>(ticket.status);
  const [reply, setReply] = useState(ticket.resolution ?? "");
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try {
      await api.updateAdminSupportTicket(ticket.id, { status, resolution: reply.trim() || undefined });
      onSaved();
    } finally {
      setBusy(false);
    }
  };
  return (
    <li className="space-y-2 rounded-2xl border bg-card p-4" data-testid="admin-ticket">
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
        <span className="font-medium">{tdr(`dr.kind.${ticket.kind}`, {}, "en")}</span>
        <span className="text-muted-foreground">{new Date(ticket.createdAt).toLocaleString("en-IN")}</span>
      </div>
      <p className="break-words text-sm">{ticket.message}</p>
      <p className="break-all text-xs text-muted-foreground">user {ticket.ownerUserId}{ticket.caseId ? ` · case ${ticket.caseId}` : ""}</p>
      <div className="flex flex-wrap items-center gap-2">
        <select
          value={status}
          onChange={(e) => setStatus(e.target.value as TicketStatus)}
          aria-label="Status"
          className="min-h-10 rounded-xl border bg-background px-3 text-sm"
        >
          {STATUSES.map((s) => <option key={s} value={s}>{tdr(`dr.status.${s}`, {}, "en")}</option>)}
        </select>
        <input
          value={reply}
          onChange={(e) => setReply(e.target.value)}
          maxLength={500}
          placeholder={tdr("dr.admin.reply", {}, lang)}
          className="min-h-10 min-w-0 flex-1 rounded-xl border bg-background px-3 text-sm"
        />
        <Button type="button" size="sm" disabled={busy} onClick={save}>{tdr("dr.admin.save", {}, lang)}</Button>
      </div>
    </li>
  );
}

/** Administrators only: what people sent about a wrong report, a correction or a privacy concern, with a status and reply. */
export default function AdminSupportPage() {
  const admin = useIsAdmin();
  const lang = useUiLang();
  const tickets = useQuery("admin-support-tickets", () => api.listAdminSupportTickets(), { enabled: admin.data === true });
  if (admin.status === "loading") return null;
  if (admin.data !== true) return <p className="py-10 text-sm text-muted-foreground">{t("admin.unavailable")}</p>;
  return (
    <div className="space-y-8" data-testid="admin-support">
      <AdminNav current="/admin/support" />
      <PageIntro title={tdr("dr.admin.title", {}, lang)}>{tdr("dr.admin.intro", {}, lang)}</PageIntro>
      {tickets.status === "success" && (tickets.data?.length ?? 0) === 0 && <p className="text-muted-foreground">{tdr("dr.admin.empty", {}, lang)}</p>}
      <ul className="space-y-3">
        {(tickets.data ?? []).map((tk) => <Row key={tk.id} ticket={tk} onSaved={() => tickets.reload()} />)}
      </ul>
    </div>
  );
}
