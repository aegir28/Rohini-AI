"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Download, FileEdit, FolderX, HandHelping, LifeBuoy, MessageSquareWarning, ShieldOff, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { PatientProfile } from "@/components/case/patient-profile";
import { FamilyManager } from "@/components/family/family-manager";
import { HistoryBack } from "@/components/layout/history-back";
import { PageHeader } from "@/components/layout/page-header";
import { SettingsCard, SettingsRow } from "@/components/settings/settings-row";
import { useUiLang } from "@/features/family/language";
import { api } from "@/lib/api";
import { tdr } from "@/i18n/data-rights-text";

type Panel = "details" | "withdraw" | "stopAi" | null;

/**
 * One screen for the five things a person may ask of us about their data: download it, correct it, withdraw consent,
 * stop AI on a case, and write to us or delete the account. Every row is one tap to the action or to its short screen.
 */
export default function PrivacyHubPage() {
  const lang = useUiLang();
  const router = useRouter();
  const [panel, setPanel] = useState<Panel>(null);
  const [state, setState] = useState<"idle" | "busy" | "done" | "failed">("idle");
  const [links, setLinks] = useState(0);

  const withdraw = async () => {
    setState("busy");
    try {
      const result = await api.withdrawAllConsents();
      setLinks(result.shareLinksRevoked);
      setState("done");
      // The app consent is cleared on the server: reload so the consent screen is shown again.
      setTimeout(() => window.location.assign("/"), 2500);
    } catch {
      setState("failed");
    }
  };

  return (
    <div className="space-y-6" data-testid="privacy-hub">
      <HistoryBack fallback="/profile" />
      <PageHeader title={tdr("dr.title", {}, lang)} description={tdr("dr.intro", {}, lang)} />

      <SettingsCard label={tdr("dr.title", {}, lang)} testId="privacy-rows">
        <SettingsRow icon={Download} label={tdr("dr.row.export", {}, lang)} value={undefined} href="/profile/privacy/export" testId="row-export" />
        <SettingsRow icon={FileEdit} label={tdr("dr.row.correct", {}, lang)} onClick={() => setPanel("details")} testId="row-correct" />
        <SettingsRow icon={MessageSquareWarning} label={tdr("dr.row.requests", {}, lang)} href="/profile/privacy/requests" testId="row-requests" />
        <SettingsRow icon={ShieldOff} label={tdr("dr.row.withdraw", {}, lang)} onClick={() => { setState("idle"); setPanel("withdraw"); }} testId="row-withdraw" />
        <SettingsRow icon={FolderX} label={tdr("dr.row.stopAi", {}, lang)} onClick={() => setPanel("stopAi")} testId="row-stop-ai" />
        <SettingsRow icon={LifeBuoy} label={tdr("dr.row.contact", {}, lang)} href="/profile/privacy/contact" testId="row-contact" />
        <SettingsRow icon={Trash2} tone="danger" label={tdr("dr.row.delete", {}, lang)} href="/profile/delete-account" testId="row-delete" />
      </SettingsCard>
      <ul className="space-y-1 px-2 text-sm text-muted-foreground">
        <li>{tdr("dr.row.exportSub", {}, lang)}</li>
        <li>{tdr("dr.row.correctSub", {}, lang)}</li>
        <li>{tdr("dr.row.withdrawSub", {}, lang)}</li>
        <li>{tdr("dr.row.stopAiSub", {}, lang)}</li>
        <li>{tdr("dr.row.deleteSub", {}, lang)}</li>
      </ul>

      <Sheet open={panel === "details"} onOpenChange={(o) => !o && setPanel(null)}>
        <SheetContent side="bottom" className="mx-auto max-h-[92dvh] max-w-lg gap-0 p-0" data-testid="correct-sheet">
          <SheetHeader className="border-b p-5 pr-14">
            <SheetTitle className="text-2xl">{tdr("dr.row.correct", {}, lang)}</SheetTitle>
            <SheetDescription className="sr-only">{tdr("dr.row.correctSub", {}, lang)}</SheetDescription>
          </SheetHeader>
          <div className="space-y-8 overflow-y-auto p-5">
            <PatientProfile />
            <FamilyManager />
          </div>
        </SheetContent>
      </Sheet>

      <Dialog open={panel === "withdraw"} onOpenChange={(o) => !o && state !== "busy" && setPanel(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="text-xl">{tdr("dr.withdraw.title", {}, lang)}</DialogTitle>
            <DialogDescription>{tdr("dr.withdraw.keep", {}, lang)}</DialogDescription>
          </DialogHeader>
          <ul className="list-disc space-y-1 pl-5">
            <li>{tdr("dr.withdraw.l1", {}, lang)}</li>
            <li>{tdr("dr.withdraw.l2", {}, lang)}</li>
            <li>{tdr("dr.withdraw.l3", {}, lang)}</li>
          </ul>
          {state === "done" && <p role="status" className="font-medium">{tdr("dr.withdraw.done", { links }, lang)}</p>}
          {state === "failed" && <p role="alert" className="text-sm text-destructive">{tdr("dr.withdraw.failed", {}, lang)}</p>}
          <DialogFooter>
            <Button variant="outline" className="min-h-12" disabled={state === "busy"} onClick={() => setPanel(null)}>
              {tdr("dr.withdraw.cancel", {}, lang)}
            </Button>
            <Button variant="destructive" className="min-h-12" disabled={state === "busy" || state === "done"} onClick={withdraw} data-testid="withdraw-confirm">
              {tdr(state === "busy" ? "dr.withdraw.busy" : "dr.withdraw.go", {}, lang)}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={panel === "stopAi"} onOpenChange={(o) => !o && setPanel(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="text-xl">{tdr("dr.stopAi.title", {}, lang)}</DialogTitle>
            <DialogDescription>{tdr("dr.stopAi.body", {}, lang)}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button className="min-h-12" onClick={() => router.push("/home")}>
              <HandHelping aria-hidden data-icon="inline-start" /> {tdr("dr.stopAi.go", {}, lang)}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
