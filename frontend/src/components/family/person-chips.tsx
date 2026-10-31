"use client";

import { useState } from "react";
import { Plus } from "lucide-react";
import type { Person } from "@/domain/types";
import { useUiLang } from "@/features/family/language";
import { tf } from "@/i18n/family-text";
import { cn } from "@/lib/utils";
import { AddPersonSheet } from "./add-person-sheet";

/** The chip's label: the owner's own entry reads "Me" (in the person's language), everyone else by the name they gave. */
export function personLabel(p: Person, lang: Parameters<typeof tf>[2]): string {
  return p.isSelf ? tf("family.me", {}, lang) : p.displayName;
}

/** "Who is this for?": Me, Papa, Maa ... and + Add. One tap picks; the choice is remembered for next time. */
export function PersonChips({
  people,
  selectedId,
  onSelect,
  canAdd,
  maxOthers,
  hideTitle,
}: {
  people: Person[];
  selectedId: string | null;
  onSelect: (p: Person) => void;
  canAdd: boolean;
  maxOthers: number;
  /** The sheet that holds the chips already has "Who is this for?" as its title. */
  hideTitle?: boolean;
}) {
  const lang = useUiLang();
  const [open, setOpen] = useState(false);
  return (
    <div className="mx-auto mb-3 max-w-2xl space-y-2" data-testid="person-chips">
      <p id="who-for" className={hideTitle ? "sr-only" : "text-sm font-medium"}>{tf("family.who", {}, lang)}</p>
      <div role="radiogroup" aria-labelledby="who-for" className="flex flex-wrap gap-2">
        {people.map((p) => (
          <button
            key={p.id}
            type="button"
            role="radio"
            aria-checked={selectedId === p.id}
            onClick={() => onSelect(p)}
            className={cn(
              "min-h-12 rounded-full border px-5 py-2 text-base transition-colors focus-visible:outline-2 focus-visible:outline-ring",
              selectedId === p.id ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-secondary",
            )}
          >
            {personLabel(p, lang)}
          </button>
        ))}
        {canAdd ? (
          <button
            type="button"
            onClick={() => setOpen(true)}
            className="inline-flex min-h-12 items-center gap-1.5 rounded-full border border-dashed px-5 py-2 text-base text-primary hover:bg-secondary focus-visible:outline-2 focus-visible:outline-ring"
          >
            <Plus aria-hidden className="size-4" /> {tf("family.add", {}, lang)}
          </button>
        ) : (
          <p className="self-center text-xs text-muted-foreground">{tf("family.limit", { n: maxOthers }, lang)}</p>
        )}
      </div>
      <AddPersonSheet open={open} onOpenChange={setOpen} onAdded={onSelect} />
    </div>
  );
}
