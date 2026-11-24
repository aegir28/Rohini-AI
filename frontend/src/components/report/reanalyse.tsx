"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { api, ApiError } from "@/lib/api";
import { apiErrorText } from "@/lib/api/error-text";
import type { ReanalysisMode } from "@/lib/api/types";
import { afterStart } from "@/features/credits/hooks";
import { caseHref } from "@/lib/case-routes";
import { t } from "@/i18n";

const MAX_NOTE = 1000;

/** Plain words for a failed start. A request the server could not read is never shown as a technical message. */
export function friendlyReanalysisMessage(e: unknown): string {
  if (e instanceof ApiError && e.code !== "VALIDATION_ERROR" && !/expected format/i.test(e.message)) {
    return apiErrorText(e, t("reanalyse.failed"));
  }
  return t("reanalyse.failed");
}

/** The dialog behind "Re-analyse": an optional note, a quick or full choice, then the same review animation as a normal run. */
export function ReanalyseDialog({ caseId, open, onOpenChange }: { caseId: string; open: boolean; onOpenChange: (o: boolean) => void }) {
  const router = useRouter();
  const [note, setNote] = useState("");
  const [mode, setMode] = useState<ReanalysisMode>("auto");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const submit = async () => {
    setBusy(true);
    setProblem(null);
    try {
      await api.startReanalysis(caseId, { note: note.trim() || undefined, mode });
      afterStart();
      onOpenChange(false);
      setNote("");
      router.push(caseHref(caseId, "/analysis"));
    } catch (e) {
      if (afterStart(e)) onOpenChange(false);
      else setProblem(friendlyReanalysisMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent data-testid="reanalyse-dialog">
        <DialogHeader>
          <DialogTitle>{t("reanalyse.title")}</DialogTitle>
          <DialogDescription>{t("reanalyse.note")}</DialogDescription>
        </DialogHeader>
        <label className="grid gap-1.5 text-sm">
          <span>{t("reanalyse.anything")}</span>
          <textarea
            value={note}
            maxLength={MAX_NOTE}
            onChange={(e) => setNote(e.target.value)}
            rows={4}
            className="rounded-xl border bg-background p-3 text-sm"
            placeholder={t("reanalyse.example")}
          />
          <span className="text-xs text-muted-foreground">{note.length}/{MAX_NOTE}</span>
        </label>
        <fieldset className="grid gap-1.5 text-sm">
          <legend className="mb-1">{t("reanalyse.thorough")}</legend>
          {([
            ["auto", "Automatic (recommended)"],
            ["quick", t("reanalyse.quick")],
            ["full", t("reanalyse.full")],
          ] as const).map(([v, label]) => (
            <label key={v} className="flex items-center gap-2">
              <input type="radio" name="reanalysis-mode" checked={mode === v} onChange={() => setMode(v)} />
              {label}
            </label>
          ))}
        </fieldset>
        {problem && <p role="alert" className="text-sm text-destructive">{problem}</p>}
        <Button onClick={submit} disabled={busy}>{busy ? "Starting…" : "Re-analyse"}</Button>
      </DialogContent>
    </Dialog>
  );
}

export function ReanalyseButton({ caseId, size, className }: { caseId: string; size?: "lg"; className?: string }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant="outline" size={size} onClick={() => setOpen(true)} data-testid="reanalyse-button" className={`no-print ${className ?? ""}`}>
        <RefreshCw aria-hidden data-icon="inline-start" /> {t("reanalyse.go")}
      </Button>
      <ReanalyseDialog caseId={caseId} open={open} onOpenChange={setOpen} />
    </>
  );
}
