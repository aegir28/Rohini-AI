"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { EditPersonSheet } from "@/components/profile/edit-person-sheet";
import { useUiLang } from "@/features/family/language";
import { useSelfProfile } from "@/features/profile/hooks";
import { tp } from "@/i18n/profile-text";
import { detailsLine } from "@/lib/profile/details";

/** Settings -> "My details": the owner's own age, sex and pregnancy status, changeable any time (age moves on by itself). */
export function PatientProfile() {
  const lang = useUiLang();
  const { self } = useSelfProfile();
  const [open, setOpen] = useState(false);
  return (
    <section aria-labelledby="patient-profile" className="space-y-3" data-testid="my-details">
      <div>
        <h2 id="patient-profile" className="text-xl">{tp("profile.settings.title", {}, lang)}</h2>
        <p className="max-w-lg text-sm text-muted-foreground">{tp("profile.settings.intro", {}, lang)}</p>
      </div>
      {self && (
        <div className="flex flex-wrap items-center gap-3">
          <p className="text-base">{detailsLine(self, lang)}</p>
          <Button variant="outline" size="sm" onClick={() => setOpen(true)}>{tp("profile.line.edit", {}, lang)}</Button>
          <EditPersonSheet person={self} open={open} onOpenChange={setOpen} />
        </div>
      )}
    </section>
  );
}
