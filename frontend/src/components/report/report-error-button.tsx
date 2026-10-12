"use client";

import { useState } from "react";
import { Flag } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useIsAdmin } from "@/features/case/hooks";
import { api } from "@/lib/api";

/** Administrators only: flag a wrong output so it can become a regression case and a lesson. Nobody else ever sees it. */
export function ReportErrorButton({ caseId, runId }: { caseId: string; runId?: string }) {
  const admin = useIsAdmin().data === true;
  const [open, setOpen] = useState(false);
  const [section, setSection] = useState("");
  const [mistake, setMistake] = useState("");
  const [note, setNote] = useState("");
  const [state, setState] = useState<"idle" | "busy" | "done" | "failed">("idle");
  if (!admin) return null;

  const submit = async () => {
    setState("busy");
    try {
      await api.reportAdminError({ caseId, runId, section: section.trim() || undefined, mistake: mistake.trim(), note: note.trim() || undefined });
      setState("done");
      setMistake("");
      setNote("");
    } catch {
      setState("failed");
    }
  };

  return (
    <>
      <Button variant="outline" onClick={() => { setState("idle"); setOpen(true); }} data-testid="report-error-button" className="no-print">
        <Flag aria-hidden data-icon="inline-start" /> Report an error
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Report an error</DialogTitle>
            <DialogDescription>Saved as a draft regression case and lesson. Visible to administrators only.</DialogDescription>
          </DialogHeader>
          <input value={section} onChange={(e) => setSection(e.target.value)} placeholder="Where (for example: Questions)" className="rounded-xl border bg-background p-2 text-sm" />
          <textarea value={mistake} onChange={(e) => setMistake(e.target.value)} rows={3} placeholder="What was wrong" className="rounded-xl border bg-background p-2 text-sm" />
          <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} placeholder="What it should say (optional)" className="rounded-xl border bg-background p-2 text-sm" />
          {state === "done" && <p role="status" className="text-sm">Saved. Thank you.</p>}
          {state === "failed" && <p role="alert" className="text-sm text-destructive">Could not save. Please try again.</p>}
          <Button onClick={submit} disabled={state === "busy" || mistake.trim().length < 3}>Send</Button>
        </DialogContent>
      </Dialog>
    </>
  );
}
