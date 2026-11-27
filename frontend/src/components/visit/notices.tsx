"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Bell } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingState } from "@/components/medical/states";
import type { Lang } from "@/domain/case-report";
import type { VisitNotice } from "@/domain/visit-patient";
import { useUiLang } from "@/features/family/language";
import { useNotices, useUnreadCount } from "@/features/visit/hooks";
import { whenLabel } from "@/features/visit/time";
import { renderNotice } from "@/i18n/notice-text";
import { tvp } from "@/i18n/visit-patient-text";
import { visitApi } from "@/lib/api/visit-patient";
import { cn } from "@/lib/utils";

/** A notice only opens a place inside the app that is about bookings. Anything else goes to the bookings list. */
export function safeNoticeHref(deepLink: string): string {
  return /^\/appointments\/?(\?booking=[A-Za-z0-9_-]{1,64})?$/.test(deepLink) ? deepLink : "/appointments/";
}

/** The bell in the app header: an unread count that refreshes on app focus and about every 60 seconds. No push needed. */
export function NoticeBell({ className }: { className?: string }) {
  const lang = useUiLang();
  const q = useUnreadCount();
  const n = q.data ?? 0;
  return (
    <Link
      href="/notices/"
      aria-label={n > 0 ? tvp("nt.bellN", { n }, lang) : tvp("nt.bell", {}, lang)}
      className={cn("relative inline-flex size-12 shrink-0 items-center justify-center rounded-full text-foreground hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring", className)}
      data-testid="notice-bell"
    >
      <Bell aria-hidden className="size-5" />
      {n > 0 && (
        <span aria-hidden className="absolute right-1.5 top-1.5 grid min-w-5 place-items-center rounded-full bg-primary px-1 text-xs font-medium leading-5 text-primary-foreground" data-testid="notice-badge">
          {n > 99 ? "99+" : n}
        </span>
      )}
    </Link>
  );
}

/**
 * What a notice says in the person's language: title and body are written here from the notice type and its params (the
 * clinic's name and the time). The server's English body is only the fallback when the params are missing.
 */
export function noticeText(n: VisitNotice, lang: Lang): { title: string; body?: string } {
  const r = renderNotice(n, n.audience, lang, whenLabel);
  return { title: r.title, body: r.body || undefined };
}

export function Inbox() {
  const lang = useUiLang();
  const router = useRouter();
  const q = useNotices();

  const open = async (n: VisitNotice) => {
    if (!n.read) await visitApi.markRead([n.id]).catch(() => undefined);
    router.push(safeNoticeHref(n.deepLink));
  };

  if (q.status === "loading" && !q.data) return <LoadingState label={tvp("common.loading", {}, lang)} rows={3} />;
  if (q.status === "error" && !q.data) return <ErrorState body={tvp("nt.error", {}, lang)} onRetry={q.reload} />;
  const items = q.data?.items ?? [];
  const unread = q.data?.unread ?? 0;
  return (
    <div className="space-y-3" data-testid="inbox">
      {unread > 0 && (
        <Button variant="outline" size="lg" className="min-h-11" onClick={() => void visitApi.markAllRead()} data-testid="mark-all-read">
          {tvp("nt.markAll", {}, lang)}
        </Button>
      )}
      {items.length === 0 ? (
        <EmptyState icon={Bell} title={tvp("nt.empty", {}, lang)} />
      ) : (
        <ul className="space-y-2">
          {items.map((n) => {
            const text = noticeText(n, lang);
            return (
              <li key={n.id}>
                <button
                  type="button"
                  onClick={() => void open(n)}
                  className={cn("surface flex min-h-16 w-full flex-col items-start gap-0.5 p-4 text-left transition-colors hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring", !n.read && "border-l-[3px] border-l-primary")}
                  data-testid="notice-row"
                  data-read={n.read}
                  aria-label={`${n.read ? "" : `${tvp("nt.unread", {}, lang)}. `}${text.title}`}
                >
                  <span className={cn("text-base text-ink", !n.read && "font-semibold")}>{text.title}</span>
                  {text.body && <span className="text-sm text-muted-foreground">{text.body}</span>}
                  <span className="text-sm text-muted-foreground">{whenLabel(n.createdAt, lang)}</span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
