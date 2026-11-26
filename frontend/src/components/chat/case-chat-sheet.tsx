"use client";

import { useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import { LoaderCircle, Send, ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import type { Lang } from "@/domain/case-report";
import type { ChatMessage } from "@/domain/types";
import { useCase } from "@/features/case/hooks";
import { useUiLang } from "@/features/family/language";
import { questionsLeft, tc } from "@/i18n/chat-text";
import { api } from "@/lib/api";
import { apiErrorText, isPaused } from "@/lib/api/error-text";
import { routeIntent, type CaseSection } from "@/lib/chat/intent";
import { cn } from "@/lib/utils";
import { caseHref } from "@/lib/case-routes";

const SUGGESTIONS = ["chat.suggest.1", "chat.suggest.2", "chat.suggest.3"] as const;
const MAX_CHARS = 500;
const FALLBACK_PATH: Partial<Record<CaseSection, [string, string]>> = {
  report: ["", "chat.section.report"],
  summary: ["", "chat.section.report"],
  questions: ["/questions", "chat.section.questions"],
  secondOpinion: ["/second-opinion", "chat.section.secondOpinion"],
  documents: ["", "chat.section.documents"],
};

/** A local message (never stored) shown when a question could not be answered: calm words, and where to look. */
interface Local {
  id: string;
  text: string;
  link?: { href: string; label: string };
}

/**
 * "Ask about your case": a bottom sheet over the report (the page does not change). It shows what the chat is, three
 * questions to start with, the conversation so far, and how many questions are left. Whatever goes wrong the person sees
 * one calm sentence, never an error; the old keyword matcher then points to the right part of the report when it can.
 */
export function CaseChatSheet({ caseId, open, onOpenChange }: { caseId: string; open: boolean; onOpenChange: (open: boolean) => void }) {
  const uiLang = useUiLang();
  const { data: theCase } = useCase(caseId);
  const lang: Lang = theCase?.reportLanguage ?? uiLang;
  const inputId = useId();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [remaining, setRemaining] = useState<number | null>(null);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [local, setLocal] = useState<Local[]>([]);
  const [loaded, setLoaded] = useState(false);
  const tail = useRef<HTMLDivElement>(null);

  // The history is read when the sheet opens; a failure just shows an empty conversation (the first question works).
  useEffect(() => {
    if (!open || loaded) return;
    let cancelled = false;
    api
      .getCaseChat(caseId)
      .then((h) => {
        if (cancelled) return;
        setMessages(h.messages);
        setRemaining(h.remaining);
      })
      .catch(() => undefined)
      .finally(() => !cancelled && setLoaded(true));
    return () => {
      cancelled = true;
    };
  }, [open, loaded, caseId]);

  useEffect(() => {
    tail.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [messages, local, busy]);

  const ask = async (raw: string) => {
    const message = raw.trim().slice(0, MAX_CHARS);
    if (!message || busy) return;
    setBusy(true);
    setLocal([]);
    try {
      const reply = await api.askAboutCase(caseId, message, lang);
      setMessages((prev) => [...prev, ...reply.messages]);
      setRemaining(reply.remaining);
      setDraft("");
    } catch (e) {
      if (isPaused(e)) {
        setLocal([{ id: `local-${Date.now()}`, text: apiErrorText(e, tc("chat.retry", {}, lang)) }]);
        return;
      }
      const section = routeIntent(message);
      const path = section ? FALLBACK_PATH[section] : undefined;
      setLocal([
        {
          id: `local-${Date.now()}`,
          text: path ? `${tc("chat.retry", {}, lang)} ${tc("chat.offline", {}, lang)}` : tc("chat.retry", {}, lang),
          link: path ? { href: caseHref(caseId, `${path[0] || "/report"}`), label: tc(path[1], {}, lang) } : undefined,
        },
      ]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="bottom" className="mx-auto flex h-[85dvh] max-w-2xl flex-col rounded-t-3xl p-0" data-testid="case-chat-sheet">
        <SheetHeader className="border-b px-5 pb-3 pt-5">
          <SheetTitle className="font-heading text-xl">{tc("chat.title", {}, lang)}</SheetTitle>
          <SheetDescription>{tc("chat.note", {}, lang)}</SheetDescription>
        </SheetHeader>

        <div className="flex-1 space-y-3 overflow-y-auto px-5 py-4" aria-live="polite">
          {messages.length === 0 && local.length === 0 && <p className="text-sm text-muted-foreground">{tc("chat.empty", {}, lang)}</p>}
          {messages.map((m) => (
            <Bubble key={m.id} message={m} lang={lang} />
          ))}
          {busy && (
            <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
              <LoaderCircle aria-hidden className="size-4 animate-spin motion-reduce:animate-none" /> {tc("chat.sending", {}, lang)}
            </p>
          )}
          {local.map((l) => (
            <div key={l.id} role="status" className="max-w-[90%] rounded-2xl bg-secondary px-4 py-3 text-sm">
              <p>{l.text}</p>
              {l.link && (
                <Link href={l.link.href} className="mt-1 inline-block font-medium text-primary underline underline-offset-4" onClick={() => onOpenChange(false)}>
                  {l.link.label}
                </Link>
              )}
            </div>
          ))}
          <div ref={tail} />
        </div>

        <div className="space-y-3 border-t px-5 pb-[max(1rem,env(safe-area-inset-bottom))] pt-3">
          <ul aria-label={tc("chat.title", {}, lang)} className="flex flex-wrap gap-2">
            {SUGGESTIONS.map((key) => (
              <li key={key}>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void ask(tc(key, {}, lang))}
                  className="min-h-11 rounded-full border bg-card px-4 py-2 text-left text-sm hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-50"
                >
                  {tc(key, {}, lang)}
                </button>
              </li>
            ))}
          </ul>
          <p data-testid="chat-left" className={cn("text-xs", remaining === 0 ? "font-medium text-foreground" : "text-muted-foreground")}>
            {remaining === null ? " " : questionsLeft(remaining, lang)}
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void ask(draft);
            }}
            className="flex items-end gap-2"
          >
            <label htmlFor={inputId} className="sr-only">
              {tc("chat.placeholder", {}, lang)}
            </label>
            <textarea
              id={inputId}
              value={draft}
              maxLength={MAX_CHARS}
              rows={2}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void ask(draft);
                }
              }}
              placeholder={tc("chat.placeholder", {}, lang)}
              className="min-h-12 flex-1 resize-none rounded-2xl border bg-background px-4 py-3 text-base focus-visible:outline-2 focus-visible:outline-ring"
            />
            <Button type="submit" size="lg" className="h-12 rounded-2xl" disabled={busy || !draft.trim()}>
              <Send aria-hidden data-icon="inline-start" /> {tc("chat.send", {}, lang)}
            </Button>
          </form>
        </div>
      </SheetContent>
    </Sheet>
  );
}

function Bubble({ message, lang }: { message: ChatMessage; lang: Lang }) {
  const mine = message.role === "user";
  const urgent = message.kind === "urgent";
  return (
    <div className={cn("flex flex-col", mine ? "items-end" : "items-start")}>
      <span className="mb-0.5 text-xs text-muted-foreground">{mine ? tc("chat.you", {}, lang) : tc("chat.sevo", {}, lang)}</span>
      <div
        role={urgent ? "alert" : undefined}
        data-kind={message.kind}
        className={cn(
          "max-w-[90%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-base leading-relaxed",
          mine ? "bg-primary text-primary-foreground" : urgent ? "border border-urgent/50 bg-urgent-soft text-foreground" : "bg-secondary text-foreground",
        )}
      >
        {urgent && <ShieldAlert aria-hidden className="mb-1 size-5 text-urgent" />}
        {message.text}
      </div>
      {message.sources.length > 0 && (
        <p className="mt-1 max-w-[90%] text-xs text-muted-foreground">{tc("chat.background", { titles: message.sources.map((s) => s.title).join(", ") }, lang)}</p>
      )}
    </div>
  );
}
