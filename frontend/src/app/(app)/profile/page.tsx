"use client";

import { prototype } from "@/lib/prototype";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { ProfileLanguage } from "@/components/case/profile-language";
import { PatientProfile } from "@/components/case/patient-profile";
import { FamilyManager } from "@/components/family/family-manager";
import { PageHeader } from "@/components/layout/page-header";
import { useAuth } from "@/features/auth/auth-context";
import { readTextSize, saveTextSize, type TextSize } from "@/features/settings/preferences";
import { PUBLIC_PAGES } from "@/content/public-pages";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

const SIZES: { value: TextSize; label: string }[] = [
  { value: "normal", label: "Standard" },
  { value: "large", label: "Large" },
  { value: "xlarge", label: "Extra large" },
];

export default function ProfilePage() {
  const { user, signOut } = useAuth();
  const router = useRouter();
  const [confirm, setConfirm] = useState(false);
  const [size, setSize] = useState<TextSize>("normal");
  // Read the stored preference after mount to avoid a hydration mismatch.
  useEffect(() => setSize(readTextSize()), []);

  const leave = () => {
    signOut();
    router.push("/");
  };

  const resetPrototype = () => {
    try {
      window.localStorage.removeItem("advisorai.mock.v1");
    } catch {
      /* ignore */
    }
    signOut();
    router.push("/");
    setTimeout(() => window.location.reload(), 50);
  };

  return (
    <div className="space-y-12">
      <PageHeader title="Settings" />

      <section aria-labelledby="acct" className="space-y-4">
        <h2 id="acct" className="text-xl">Your account</h2>
        <div className="flex items-center gap-4">
          <span aria-hidden className="grid size-14 place-items-center rounded-full bg-secondary font-heading text-2xl text-secondary-foreground">
            {(user?.displayName ?? "D").slice(0, 1).toUpperCase()}
          </span>
          <div className="min-w-0">
            <p className="font-medium">{user?.displayName}</p>
            <p className="truncate text-muted-foreground">{user?.email}</p>
            <p className="text-sm text-muted-foreground">Consent given {user?.consentedAt ? formatDate(user.consentedAt) : "—"}.</p>
          </div>
        </div>
        <p className="max-w-lg text-sm text-muted-foreground">
          Your name and email stay with your account. They are never part of an analysis, and cases are shown by name you chose, not by your identity.
        </p>
        <Button variant="outline" onClick={leave}>Sign out</Button>
      </section>

      <section aria-labelledby="read" className="space-y-4">
        <h2 id="read" className="text-xl">Reading comfort</h2>
        <RadioGroup
          value={size}
          onValueChange={(v) => { setSize(v as TextSize); saveTextSize(v as TextSize); }}
          className="flex flex-wrap gap-3"
          aria-label="Text size"
        >
          {SIZES.map((s) => (
            <label key={s.value} className="flex cursor-pointer items-center gap-2 rounded-full border px-4 py-2 has-data-checked:border-primary has-data-checked:bg-accent/50">
              <RadioGroupItem value={s.value} /> {s.label}
            </label>
          ))}
        </RadioGroup>
      </section>

      <PatientProfile />

      <FamilyManager />

      <ProfileLanguage />

      <section aria-labelledby="about" className="space-y-3">
        <h2 id="about" className="text-xl">About and privacy</h2>
        <ul className="max-w-lg divide-y rounded-2xl border">
          {PUBLIC_PAGES.map((p) => (
            <li key={p.slug}>
              <Link href={`/${p.slug}`} className="flex min-h-12 items-center justify-between px-4 py-3 hover:bg-secondary/60">
                <span>{p.title}</span>
                <span aria-hidden className="text-muted-foreground">›</span>
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="danger" className="space-y-3">
        <h2 id="danger" className="text-xl">Delete my account</h2>
        <p className="max-w-lg text-sm text-muted-foreground">
          Removes your account, cases, documents and photos for good. You will be asked to confirm.
        </p>
        <Link href="/profile/delete-account" className={cn(buttonVariants({ variant: "outline" }), "min-h-12 border-destructive text-destructive")}>
          Delete my account…
        </Link>
      </section>

      {prototype && (
      <section aria-labelledby="data" className="space-y-3">
        <h2 id="data" className="text-xl">Local test data</h2>
        <p className="max-w-lg text-sm text-muted-foreground">
          Everything here lives only in this browser. Reset to remove cases you created, notes and sign-in.
        </p>
        <Button variant="destructive" onClick={() => setConfirm(true)}>Reset local test data</Button>
      </section>
      )}

      <Dialog open={confirm} onOpenChange={setConfirm}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="font-heading text-xl">Reset all local test data?</DialogTitle>
            <DialogDescription>This clears your created cases, question notes and sign-in on this device.</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirm(false)}>Cancel</Button>
            <Button variant="destructive" onClick={resetPrototype}>Reset everything</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
