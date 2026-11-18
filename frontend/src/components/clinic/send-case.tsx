"use client";

import { useState } from "react";
import Link from "next/link";
import { Check, FolderOpen } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState, LoadingState } from "@/components/medical/states";
import type { CaseSummary } from "@/domain/types";
import { caseTitle } from "@/components/case/case-row";
import { useCases } from "@/features/case/hooks";
import { useUiLang } from "@/features/family/language";
import { tcl } from "@/i18n/clinic-text";
import { api } from "@/lib/api";
import { useQuery } from "@/lib/use-query";
import { cn } from "@/lib/utils";

/** A case that can be sent: the review has finished and there is a report to show. */
const sendable = (c: CaseSummary) => (c.status === "complete" || c.status === "partial") && !!c.runId;

/**
 * The page a patient reaches from a clinic's link: the clinic's name, the patient's own finished cases, and one
 * button. Nothing is sent until they choose a case and tap it. A clinic that is not taking cases reads the same as a
 * code that never existed, and says only that.
 */
export function SendCase({ code }: { code: string }) {
  const lang = useUiLang();
  const clinic = useQuery(`clinic-lookup:${code}`, () => api.lookupClinic(code).catch(() => null));
  const cases = useCases();
  const [chosen, setChosen] = useState<string | null>(null);
  const [consent, setConsent] = useState(false);
  const [label, setLabel] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");

  if (clinic.status === "loading" && clinic.data === undefined) return <LoadingState rows={2} />;
  if (!clinic.data) return <EmptyState icon={FolderOpen} title={tcl("send.closed", {}, lang)} />;
  const name = clinic.data.label;
  const ready = (cases.data ?? []).filter(sendable);

  const send = async () => {
    const picked = ready.find((c) => c.id === chosen);
    if (!picked?.runId) return;
    setState("sending");
    try {
      await api.sendCaseToClinic(code, picked.id, picked.runId, label.trim() || undefined);
      setState("sent");
    } catch {
      setState("error");
    }
  };

  if (state === "sent") {
    return (
      <div className="surface flex items-center gap-3 border-l-[3px] border-l-ok p-5" role="status" data-testid="send-done">
        <Check aria-hidden className="size-6 shrink-0 text-ok" />
        <p>{tcl("send.sent", { clinic: name }, lang)}</p>
      </div>
    );
  }

  return (
    <div className="space-y-4" data-testid="send-case">
      <p className="text-muted-foreground">{tcl("send.intro", { clinic: name }, lang)}</p>
      {cases.status === "loading" && !cases.data && <LoadingState rows={2} />}
      {cases.data && ready.length === 0 && (
        <EmptyState icon={FolderOpen} title={tcl("send.none", {}, lang)} action={{ label: tcl("send.start", {}, lang), href: "/home" }} />
      )}
      {ready.length > 0 && (
        <fieldset className="space-y-2">
          <legend className="sr-only">{tcl("send.title", { clinic: name }, lang)}</legend>
          {ready.map((c) => (
            <label
              key={c.id}
              className={cn(
                "surface flex min-h-14 cursor-pointer items-center gap-3 p-4",
                chosen === c.id && "border-primary ring-2 ring-primary/30",
              )}
            >
              <input
                type="radio"
                name="case"
                value={c.id}
                checked={chosen === c.id}
                onChange={() => setChosen(c.id)}
                className="size-4 accent-[var(--accent-brand)]"
              />
              <span className="min-w-0 truncate font-medium">{caseTitle(c)}</span>
            </label>
          ))}
          <div className="space-y-1">
            <label htmlFor="send-label" className="text-sm font-medium">
              {tcl("send.label", {}, lang)}
            </label>
            <input
              id="send-label"
              value={label}
              maxLength={80}
              onChange={(e) => setLabel(e.target.value)}
              className="block h-11 w-full rounded-xl border bg-card px-3 text-base"
            />
            <p className="text-sm text-muted-foreground">{tcl("send.labelHint", {}, lang)}</p>
          </div>
          <label className="flex cursor-pointer items-start gap-3 text-sm">
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
              className="mt-0.5 size-4 shrink-0 accent-[var(--accent-brand)]"
              data-testid="send-consent"
            />
            <span>{tcl("send.consent", { clinic: name }, lang)}</span>
          </label>
          <p className="text-sm text-muted-foreground">{tcl("send.privacy", { clinic: name }, lang)}</p>
          <Button size="lg" disabled={!chosen || !consent || state === "sending"} onClick={() => void send()}>
            {state === "sending" ? tcl("send.sending", {}, lang) : tcl("send.send", {}, lang)}
          </Button>
          {state === "error" && (
            <p role="alert" className="text-sm text-destructive">
              {tcl("send.error", {}, lang)}
            </p>
          )}
        </fieldset>
      )}
      <p className="sr-only">
        <Link href="/home">{tcl("send.start", {}, lang)}</Link>
      </p>
    </div>
  );
}
