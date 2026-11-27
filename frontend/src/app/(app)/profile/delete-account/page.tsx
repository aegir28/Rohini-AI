"use client";

import { clearHealthDataOnDevice } from "@/lib/app/clear-local-data";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { HistoryBack } from "@/components/layout/history-back";
import { PageHeader } from "@/components/layout/page-header";
import { useAuth } from "@/features/auth/auth-context";
import { api } from "@/lib/api";
import { DeletionReceiptView } from "@/components/privacy/deletion-receipt";
import { useUiLang } from "@/features/family/language";
import type { DeletionReceipt } from "@/lib/api/http/data-rights";
import { t } from "@/i18n";

const WORD = "DELETE";

/** A full screen, not a pop-up: deleting an account cannot be undone, so the person reads first and types a word. */
export default function DeleteAccountPage() {
  const { signOut } = useAuth();
  const router = useRouter();
  const [word, setWord] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const [receipt, setReceipt] = useState<DeletionReceipt | null>(null);
  const lang = useUiLang();

  const confirm = async () => {
    setBusy(true);
    setFailed(false);
    let issued: DeletionReceipt | null = null;
    try {
      issued = await api.deleteAccount();
    } catch {
      setBusy(false);
      setFailed(true);
      return;
    }
    clearHealthDataOnDevice(); // before sign-out too: nothing may stay if sign-out fails halfway
    if (issued) {
      // Show what was removed and what is kept before the person leaves; signing out waits for "Done".
      setReceipt(issued);
      return;
    }
    signOut();
    router.replace("/");
  };

  if (receipt) {
    return (
      <DeletionReceiptView
        receipt={receipt}
        lang={lang}
        onDone={() => {
          signOut();
          router.replace("/");
        }}
      />
    );
  }

  return (
    <div className="mx-auto max-w-lg space-y-8">
      <HistoryBack fallback="/profile" />
      <PageHeader title={t("del.title")} />

      <section className="space-y-3">
        <p>{t("del.intro")}</p>
        <ul className="list-disc space-y-1 pl-5">
          <li>{t("del.l1")}</li>
          <li>{t("del.l2")}</li>
          <li>{t("del.l3")}</li>
          <li>{t("del.l4")}</li>
        </ul>
        <p className="font-medium">{t("del.undone")}</p>
        <p className="text-sm text-muted-foreground">
          {t("del.keep")}
        </p>
      </section>

      <section className="space-y-3">
        <Label htmlFor="confirm-word">{t("del.type", { word: WORD })}</Label>
        <Input
          id="confirm-word"
          value={word}
          onChange={(e) => setWord(e.target.value)}
          autoCapitalize="characters"
          autoComplete="off"
          autoCorrect="off"
          spellCheck={false}
          className="min-h-12"
        />
        {failed && (
          <p role="alert" className="text-sm text-destructive">
            {t("del.failed")}
          </p>
        )}
        <div className="flex flex-col gap-3 sm:flex-row">
          <Button variant="destructive" className="min-h-12" disabled={word !== WORD || busy} onClick={confirm}>
            {busy ? "Deleting…" : t("del.title")}
          </Button>
          <Button variant="outline" className="min-h-12" disabled={busy} onClick={() => router.back()}>
            {t("del.keepAccount")}
          </Button>
        </div>
      </section>
    </div>
  );
}
