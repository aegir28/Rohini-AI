"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { HistoryBack } from "@/components/layout/history-back";
import { PageHeader } from "@/components/layout/page-header";
import { useAuth } from "@/features/auth/auth-context";
import { api } from "@/lib/api";

const WORD = "DELETE";

/** A full screen, not a pop-up: deleting an account cannot be undone, so the person reads first and types a word. */
export default function DeleteAccountPage() {
  const { signOut } = useAuth();
  const router = useRouter();
  const [word, setWord] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  const confirm = async () => {
    setBusy(true);
    setFailed(false);
    try {
      await api.deleteAccount();
    } catch {
      setBusy(false);
      setFailed(true);
      return;
    }
    signOut();
    router.replace("/");
  };

  return (
    <div className="mx-auto max-w-lg space-y-8">
      <HistoryBack fallback="/profile" />
      <PageHeader title="Delete my account" />

      <section className="space-y-3">
        <p>This removes your account and everything you stored in it:</p>
        <ul className="list-disc space-y-1 pl-5">
          <li>your cases, reports and chat messages</li>
          <li>the documents and photos you uploaded</li>
          <li>your family members, notes and credits</li>
          <li>your sign-in</li>
        </ul>
        <p className="font-medium">This cannot be undone. We cannot bring any of it back.</p>
        <p className="text-sm text-muted-foreground">
          Download any report you want to keep first. A record that a purchase was made may be kept without your name, for accounting.
        </p>
      </section>

      <section className="space-y-3">
        <Label htmlFor="confirm-word">To go ahead, type {WORD} below.</Label>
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
            We could not finish deleting your account. Nothing has been lost; please try again in a moment.
          </p>
        )}
        <div className="flex flex-col gap-3 sm:flex-row">
          <Button variant="destructive" className="min-h-12" disabled={word !== WORD || busy} onClick={confirm}>
            {busy ? "Deleting…" : "Delete my account"}
          </Button>
          <Button variant="outline" className="min-h-12" disabled={busy} onClick={() => router.back()}>
            Keep my account
          </Button>
        </div>
      </section>
    </div>
  );
}
