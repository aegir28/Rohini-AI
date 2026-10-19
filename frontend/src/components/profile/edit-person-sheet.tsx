"use client";

import { useEffect, useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import type { Person } from "@/domain/types";
import { familyChanged } from "@/features/family/hooks";
import { useUiLang } from "@/features/family/language";
import { tp } from "@/i18n/profile-text";
import { api } from "@/lib/api";
import { detailsFromPerson, detailsProblem, detailsToPatch, type Details } from "@/lib/profile/details";
import { DetailsFields } from "./details-fields";

const PROBLEM_KEY = { age: "profile.needAge", months: "profile.needMonths", sex: "profile.needSex" } as const;

/** A small sheet to change a person's age, sex and pregnancy status (and a family member's name). No page change. */
export function EditPersonSheet({ person, open, onOpenChange }: { person: Person; open: boolean; onOpenChange: (open: boolean) => void }) {
  const lang = useUiLang();
  const errId = useId();
  const nameId = useId();
  const [details, setDetails] = useState<Details>(() => detailsFromPerson(person));
  const [name, setName] = useState(person.displayName);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (open) {
      setDetails(detailsFromPerson(person));
      setName(person.displayName);
      setProblem(null);
    }
  }, [open, person]);

  const save = async () => {
    const bad = detailsProblem(details);
    if (bad) return setProblem(tp(PROBLEM_KEY[bad], {}, lang));
    setBusy(true);
    setProblem(null);
    try {
      await api.updatePerson(person.id, { ...detailsToPatch(details), ...(!person.isSelf && name.trim() && name.trim() !== person.displayName ? { displayName: name.trim() } : {}) });
      familyChanged();
      onOpenChange(false);
    } catch {
      setProblem(tp("profile.failed", {}, lang));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="bottom" className="max-h-[92dvh] overflow-y-auto rounded-t-3xl px-5 pb-8 sm:mx-auto sm:max-w-lg" data-testid="edit-person-sheet">
        <SheetHeader>
          <SheetTitle className="font-heading text-xl">{tp("profile.edit.title", {}, lang)}</SheetTitle>
        </SheetHeader>
        <div className="mt-4 space-y-5">
          {!person.isSelf && (
            <div className="space-y-1.5">
              <Label htmlFor={nameId}>{tp("profile.name", {}, lang)}</Label>
              <Input id={nameId} value={name} maxLength={40} onChange={(e) => setName(e.target.value)} className="h-11" />
            </div>
          )}
          <DetailsFields value={details} onChange={setDetails} lang={lang} errorId={errId} />
          {problem && <p id={errId} role="alert" className="text-sm font-medium text-destructive">{problem}</p>}
          <div className="flex gap-3">
            <Button type="button" size="lg" className="h-12 flex-1 rounded-2xl" onClick={() => void save()} disabled={busy}>
              {busy ? tp("profile.saving", {}, lang) : tp("profile.save", {}, lang)}
            </Button>
            <Button type="button" size="lg" variant="outline" className="h-12 rounded-2xl" onClick={() => onOpenChange(false)}>
              {tp("profile.cancel", {}, lang)}
            </Button>
          </div>
        </div>
      </SheetContent>
    </Sheet>
  );
}
