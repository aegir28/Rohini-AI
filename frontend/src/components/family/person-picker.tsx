"use client";

import { useState } from "react";
import { ChevronDown, Users } from "lucide-react";
import type { Person } from "@/domain/types";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { tf } from "@/i18n/family-text";
import { PersonChips, personLabel } from "./person-chips";

/**
 * "For: Me": a pill above the message box that opens "Who is this for?" in a bottom sheet. The caller shows it only when
 * the account has family members; with only the owner there is nothing to choose and nothing is shown.
 */
export function PersonPicker({
  people,
  selectedId,
  onSelect,
  canAdd,
  maxOthers,
}: {
  people: Person[];
  selectedId: string | null;
  onSelect: (p: Person) => void;
  canAdd: boolean;
  maxOthers: number;
}) {
  const [open, setOpen] = useState(false);
  const lang = useUiLang();
  const selected = people.find((p) => p.id === selectedId) ?? people[0];
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-haspopup="dialog"
        data-testid="person-picker"
        className="inline-flex h-12 items-center gap-2 rounded-full border border-border-strong bg-card px-4 text-base font-medium hover:bg-card-raised focus-visible:outline-2 focus-visible:outline-ring"
      >
        <Users aria-hidden className="size-5 text-muted-foreground" />
        {ta("new.for", { name: selected ? personLabel(selected, lang) : tf("family.me", {}, lang) }, lang)}
        <ChevronDown aria-hidden className="size-4 text-muted-foreground" />
      </button>
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side="bottom" className="mx-auto max-w-lg gap-0 p-0" data-testid="person-picker-sheet">
          <SheetHeader className="p-5 pr-14">
            <SheetTitle className="text-2xl">{tf("family.who", {}, lang)}</SheetTitle>
            <SheetDescription className="sr-only">{ta("new.forPick", {}, lang)}</SheetDescription>
          </SheetHeader>
          <div className="px-5 pb-5">
            <PersonChips
              people={people}
              selectedId={selectedId}
              onSelect={(p) => {
                onSelect(p);
                setOpen(false);
              }}
              canAdd={canAdd}
              maxOthers={maxOthers}
              hideTitle
            />
          </div>
        </SheetContent>
      </Sheet>
    </>
  );
}
