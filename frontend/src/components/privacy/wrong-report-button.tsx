"use client";

import { useState } from "react";
import Link from "next/link";
import { Flag } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useUiLang } from "@/features/family/language";
import { tdr } from "@/i18n/data-rights-text";
import { TicketForm } from "./ticket-form";

/**
 * For everyone who owns a report: "Report a problem with this report". It files a request tied to this case that the person
 * can follow (with its status) under Settings > My data and privacy > My requests. The administrator's own "Report an
 * error" tool is separate and unchanged.
 */
export function WrongReportButton({ caseId }: { caseId: string }) {
  const lang = useUiLang();
  const [open, setOpen] = useState(false);
  const [sent, setSent] = useState(false);
  return (
    <>
      <Button
        type="button"
        variant="outline"
        className="no-print min-h-12"
        data-testid="wrong-report-button"
        onClick={() => {
          setSent(false);
          setOpen(true);
        }}
      >
        <Flag aria-hidden data-icon="inline-start" /> {tdr("dr.wrong.button", {}, lang)}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{tdr("dr.wrong.title", {}, lang)}</DialogTitle>
            <DialogDescription>{tdr("dr.wrong.body", {}, lang)}</DialogDescription>
          </DialogHeader>
          <TicketForm kinds={["report_error"]} caseId={caseId} lang={lang} sentKey="dr.wrong.sent" onSent={() => setSent(true)} />
          {sent && (
            <Link href="/profile/privacy/requests" className="text-sm font-medium underline underline-offset-4">
              {tdr("dr.row.requests", {}, lang)}
            </Link>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}
