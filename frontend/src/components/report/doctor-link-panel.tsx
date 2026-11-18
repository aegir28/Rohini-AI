"use client";

import { shareOrigin } from "@/lib/links";
import { useState } from "react";
import { Check, Copy, Share2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import type { ShareLinkFeedback, ShareLinkSummary } from "@/domain/case-share";
import { api, ApiError } from "@/lib/api";
import { useQuery } from "@/lib/use-query";
import { t } from "@/i18n";
import { cn } from "@/lib/utils";

/** "12 May 2026", from an ISO string, without a time-zone shift for the day shown. */
function humanDate(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric" }).format(d);
}

const STATUS_DOT: Record<ShareLinkSummary["status"], string> = {
  active: "bg-ok",
  expired: "bg-faint",
  revoked: "bg-faint",
  exhausted: "bg-watch",
};

function LinkRow({ link, onRevoke }: { link: ShareLinkSummary; onRevoke: (id: string) => Promise<void> }) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const views = link.maxViews !== undefined ? t("dl.views", { n: link.viewCount, max: link.maxViews }) : t("dl.viewsUnlimited", { n: link.viewCount });
  return (
    <li className="surface flex flex-wrap items-center justify-between gap-3 p-3">
      <div className="min-w-0">
        <p className="flex items-center gap-2 font-medium">
          <span aria-hidden className={cn("size-2 shrink-0 rounded-full", STATUS_DOT[link.status])} />
          {t(`dl.status.${link.status}`)}
          {link.note && <span className="truncate text-muted-foreground">· {link.note}</span>}
        </p>
        <p className="text-sm text-muted-foreground">
          {views}
          {link.status === "active" && ` · ${t("dl.expires", { date: humanDate(link.expiresAt) })}`}
        </p>
      </div>
      {link.status === "active" && (
        <div className="flex items-center gap-2">
          {confirming ? (
            <>
              <span className="text-sm">{t("dl.revokeConfirm")}</span>
              <Button
                size="sm"
                variant="destructive"
                disabled={busy}
                onClick={() =>
                  void (async () => {
                    setBusy(true);
                    await onRevoke(link.id);
                    setBusy(false);
                    setConfirming(false);
                  })()
                }
              >
                {busy ? t("dl.revoking") : t("dl.revoke")}
              </Button>
              <Button size="sm" variant="outline" onClick={() => setConfirming(false)}>
                {t("common.cancel")}
              </Button>
            </>
          ) : (
            <Button size="sm" variant="outline" onClick={() => setConfirming(true)}>
              {t("dl.revoke")}
            </Button>
          )}
        </div>
      )}
    </li>
  );
}

function FeedbackRow({ item }: { item: ShareLinkFeedback }) {
  return (
    <li className="surface p-3">
      <p className="font-medium">{t(`dl.feedback.${item.rating}`)}</p>
      {item.note && <p className="text-sm text-muted-foreground">{item.note}</p>}
      <p className="text-xs text-muted-foreground">{humanDate(item.createdAt)}</p>
    </li>
  );
}

/**
 * "Send a link to your doctor": create a no-login share link for the case's current review, list existing links
 * with their status, let the person switch one off, and show any rating a doctor has left. `runId` is the run
 * whose report the new link would freeze (the current version); nothing is sent until "Create a link" is tapped.
 */
export function DoctorLinkPanel({ caseId, runId }: { caseId: string; runId: string | undefined }) {
  const links = useQuery(`share-links:${caseId}`, () => api.listShareLinks(caseId));
  const feedback = useQuery(`share-feedback:${caseId}`, () => api.listShareFeedback(caseId));
  const [note, setNote] = useState("");
  const [creating, setCreating] = useState(false);
  const [created, setCreated] = useState<{ token: string; url: string } | null>(null);
  const [copied, setCopied] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const create = async () => {
    if (!runId) {
      setProblem(t("dl.notReady"));
      return;
    }
    setProblem(null);
    setCreating(true);
    try {
      const result = await api.createShareLink(caseId, { runId, note: note.trim() || undefined });
      const origin = shareOrigin();
      if (!origin) {
        setProblem(t("dl.failed"));
        return;
      }
      const url = `${origin}/shared/${result.token}`;
      setCreated({ token: result.token, url });
      setNote("");
      links.reload();
    } catch (e) {
      setProblem(e instanceof ApiError && e.code === "SHARE_LINK_NOT_READY" ? t("dl.notReady") : t("dl.failed"));
    } finally {
      setCreating(false);
    }
  };

  const revoke = async (id: string) => {
    try {
      await api.revokeShareLink(caseId, id);
      links.reload();
    } catch {
      setProblem(t("dl.failed"));
    }
  };

  const copy = async (url: string) => {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };
  const shareUrl = async (url: string) => {
    if (navigator.share) await navigator.share({ url }).catch(() => undefined);
    else await copy(url);
  };

  return (
    <div className="space-y-4" data-testid="doctor-link-panel">
      {created ? (
        <div className="surface space-y-3 border-l-[3px] border-l-ok p-4">
          <p className="font-medium">{t("dl.created.title")}</p>
          <p className="text-sm text-muted-foreground">{t("dl.created.body")}</p>
          <p className="truncate rounded-xl border bg-card-raised px-3 py-2 font-mono text-sm">{created.url}</p>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" onClick={() => void copy(created.url)}>
              <Copy aria-hidden data-icon="inline-start" className="size-4" /> {copied ? t("dl.copied") : t("dl.copy")}
            </Button>
            {typeof navigator !== "undefined" && typeof navigator.share === "function" && (
              <Button size="sm" variant="outline" onClick={() => void shareUrl(created.url)}>
                <Share2 aria-hidden data-icon="inline-start" className="size-4" /> {t("dl.share")}
              </Button>
            )}
            <Button size="sm" variant="ghost" onClick={() => setCreated(null)}>
              <Check aria-hidden data-icon="inline-start" className="size-4" /> {t("dl.done")}
            </Button>
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap items-end gap-2">
          <Textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder={t("dl.note.placeholder")}
            rows={1}
            className="min-w-0 flex-1"
            maxLength={200}
          />
          <Button onClick={() => void create()} disabled={creating}>
            {creating ? t("dl.creating") : t("dl.create")}
          </Button>
        </div>
      )}
      {problem && <p role="alert" className="text-sm text-destructive">{problem}</p>}

      {(links.data?.length ?? 0) > 0 && (
        <div className="space-y-2">
          <h3 className="font-medium">{t("dl.yourLinks")}</h3>
          <ul className="space-y-2">
            {(links.data ?? []).map((l) => (
              <LinkRow key={l.id} link={l} onRevoke={revoke} />
            ))}
          </ul>
        </div>
      )}

      {(feedback.data?.length ?? 0) > 0 && (
        <div className="space-y-2">
          <h3 className="font-medium">{t("dl.feedback.title")}</h3>
          <ul className="space-y-2">
            {(feedback.data ?? []).map((f) => (
              <FeedbackRow key={`${f.linkId}-${f.createdAt}`} item={f} />
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
