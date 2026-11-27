"use client";

import { useEffect, useState } from "react";
import { Bell, BellOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { LoadingState } from "@/components/medical/states";
import type { Lang } from "@/domain/case-report";
import type { ClinicNotice } from "@/domain/visit-clinic";
import { disablePush, enablePush, pushSupported } from "@/features/push/push";
import { readNotify, saveNotify } from "@/features/settings/notify";
import { visitClinicApi } from "@/lib/api/visit-clinic";
import { istWhen } from "@/lib/visit-clinic/logic";
import { renderNotice } from "@/i18n/notice-text";
import { tvc } from "@/i18n/visit-clinic-text";
import { cn } from "@/lib/utils";
import { Message, TAP } from "./parts";

/** Where a notice's deep link goes: `/clinic?partner=<id>&request=<booking id>`. Anything else opens nothing. */
export function parseDeepLink(link: string): { partnerId?: string; requestId?: string } {
  try {
    const url = new URL(link, "https://app.invalid");
    if (url.pathname.replace(/\/+$/, "") !== "/clinic") return {};
    return { partnerId: url.searchParams.get("partner") ?? undefined, requestId: url.searchParams.get("request") ?? undefined };
  } catch {
    return {};
  }
}

/** Title and body in the clinic's language, written from the notice type and params; the server's English is the fallback. */
export const noticeText = (n: ClinicNotice, lang: Lang) => renderNotice(n, "clinic", lang, istWhen);
export const noticeTitle = (n: ClinicNotice, lang: Lang) => noticeText(n, lang).title || tvc("vc.nt.type.other", {}, lang);

type PushState = "unsupported" | "on" | "off" | "unset";
function usePushState(account: string | null): [PushState, (s: PushState) => void] {
  const [state, setState] = useState<PushState>("unsupported");
  useEffect(() => {
    // Read the saved choice on the phone after mount (localStorage is not there on the server).
    setState(pushSupported() ? readNotify(account) : "unsupported");
  }, [account]);
  return [state, setState];
}

/**
 * Whether this phone will be told about new requests, said plainly. The inbox is the sure path; this is an add-on.
 * `prompt` asks once (while the choice is still unset); "off" and "unsupported" are always shown clearly.
 */
export function NotifyStatus({ account, lang, prompt }: { account: string | null; lang: Lang; prompt?: boolean }) {
  const [state, setState] = usePushState(account);
  const [denied, setDenied] = useState(false);
  if (prompt && state !== "unset") return null;
  const turnOn = async () => {
    if (!account) return;
    const result = await enablePush(account, lang);
    setDenied(result === "denied");
    setState(result === "ok" ? "on" : "off");
  };
  const notNow = () => {
    saveNotify(account, "off");
    setState("off");
  };
  const turnOff = async () => {
    if (account) await disablePush(account);
    setState("off");
  };
  if (state === "on") {
    return (
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-secondary px-3 py-2 text-sm" data-testid="notify-on">
        <span className="flex items-center gap-2"><Bell aria-hidden className="size-4" /> {tvc("vc.nt.on", {}, lang)}</span>
        {!prompt && <Button variant="ghost" className={TAP} onClick={() => void turnOff()}>{tvc("vc.nt.notNow", {}, lang)}</Button>}
      </div>
    );
  }
  if (state === "unsupported") {
    return prompt ? null : (
      <p className="flex items-start gap-2 rounded-xl bg-secondary px-3 py-2 text-sm" data-testid="notify-unsupported"><BellOff aria-hidden className="mt-0.5 size-4 shrink-0" /> {tvc("vc.nt.unsupported", {}, lang)}</p>
    );
  }
  return (
    <div className="space-y-2 rounded-xl border border-destructive/40 bg-destructive/5 px-3 py-3" role="region" aria-label={tvc("vc.nt.turnOn", {}, lang)} data-testid="notify-off">
      <p className="flex items-start gap-2 text-base"><BellOff aria-hidden className="mt-0.5 size-4 shrink-0" /> {tvc("vc.nt.off", {}, lang)}</p>
      {denied && <p className="text-sm">{tvc("vc.nt.denied", {}, lang)}</p>}
      <div className="flex flex-wrap gap-2">
        <Button className={TAP} onClick={() => void turnOn()}>{tvc("vc.nt.turnOn", {}, lang)}</Button>
        {state === "unset" && <Button variant="ghost" className={TAP} onClick={notNow}>{tvc("vc.nt.notNow", {}, lang)}</Button>}
      </div>
      <p className="text-sm text-muted-foreground">{tvc("vc.nt.pushNote", {}, lang)}</p>
    </div>
  );
}

/**
 * NOTICES INBOX: new requests, cancellations and expiries, with an unread count. It refreshes when you come back to the
 * page and about every 60 seconds while it is open (the hook); it does not rely on push.
 */
export function NoticesScreen({ pid, notices, reload, lang, account, onOpenRequest }: { pid: string; notices: { items: ClinicNotice[]; unread: number } | undefined; reload: () => void; lang: Lang; account: string | null; onOpenRequest: (requestId: string) => void }) {
  const [error, setError] = useState(false);
  if (!notices) return <LoadingState rows={3} />;
  const mine = notices.items.filter((n) => !n.partnerId || n.partnerId === pid);
  const unread = mine.filter((n) => !n.read).length;
  const open = (n: ClinicNotice) => {
    const target = parseDeepLink(n.deepLink);
    if (!n.read) void visitClinicApi.markNoticesRead([n.id]).then(reload, () => undefined);
    if (target.requestId) onOpenRequest(target.requestId);
  };
  const markAll = async () => {
    setError(false);
    try {
      await visitClinicApi.markAllNoticesRead();
      reload();
    } catch {
      setError(true);
    }
  };
  return (
    <div className="space-y-4" data-testid="notices">
      <NotifyStatus account={account} lang={lang} />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-medium" data-testid="unread-count" aria-live="polite">{tvc("vc.nt.unread", { n: unread }, lang)}</p>
        <div className="flex gap-2">
          <Button variant="outline" className={TAP} onClick={reload}>{tvc("vc.nt.refresh", {}, lang)}</Button>
          <Button variant="outline" className={TAP} disabled={unread === 0} onClick={() => void markAll()}>{tvc("vc.nt.markAll", {}, lang)}</Button>
        </div>
      </div>
      <p className="text-sm text-muted-foreground">{tvc("vc.nt.auto", {}, lang)}</p>
      {error && <Message kind="error">{tvc("vc.err.generic", {}, lang)}</Message>}
      {mine.length === 0 && <p className="text-muted-foreground">{tvc("vc.nt.none", {}, lang)}</p>}
      <ul className="space-y-2">
        {mine.map((n) => (
          <li key={n.id}>
            <button type="button" onClick={() => open(n)} className={cn("surface flex min-h-14 w-full items-start gap-3 p-4 text-left", !n.read && "border-primary")} data-testid="notice-row" data-read={n.read}>
              <span aria-hidden className={cn("mt-2 size-2.5 shrink-0 rounded-full", n.read ? "bg-transparent" : "bg-primary")} />
              <span className="space-y-0.5">
                <span className={cn("block text-base", !n.read && "font-bold")}>{noticeTitle(n, lang)}</span>
                <span className="block text-sm" data-testid="notice-body">{noticeText(n, lang).body}</span>
                <span className="block text-sm text-muted-foreground">{istWhen(n.createdAt, lang)}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
