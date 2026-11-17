"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { EditPersonSheet } from "@/components/profile/edit-person-sheet";
import type { Person } from "@/domain/types";
import { familyChanged, usePeople } from "@/features/family/hooks";
import { useUiLang } from "@/features/family/language";
import { api } from "@/lib/api";
import { tf } from "@/i18n/family-text";
import { AddPersonSheet } from "./add-person-sheet";
import { PersonTrends } from "./person-trends";
import { personLabel } from "./person-chips";

function ageText(p: Person, lang: Parameters<typeof tf>[2]): string {
  if (p.ageYears === undefined) return p.dateOfBirth ?? "";
  if (p.ageYears < 1 && p.ageMonths !== undefined) return tf("family.ageMonthsOld", { n: p.ageMonths }, lang);
  return tf("family.ageYearsOld", { n: p.ageYears }, lang);
}

/** The Profile page's "Family": see, rename and remove the people an account looks after (add opens the same sheet). */
export function FamilyManager() {
  const lang = useUiLang();
  const people = usePeople();
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<Person | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);
  const [trendsFor, setTrendsFor] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const t = (key: string, vars?: Record<string, string | number>) => tf(key, vars, lang);

  const act = async (fn: () => Promise<unknown>) => {
    setProblem(null);
    try {
      await fn();
      familyChanged();
    } catch {
      setProblem(t("family.manage.failed"));
    }
  };

  const list = people.data;
  return (
    <section aria-labelledby="family-h" className="space-y-4" data-testid="family-manager">
      <div>
        <h2 id="family-h" className="text-xl">{t("family.manage.title")}</h2>
        <p className="max-w-lg text-sm text-muted-foreground">{t("family.manage.intro")}</p>
      </div>
      {people.status === "error" && <p role="alert" className="text-sm text-destructive">{t("family.loadFailed")}</p>}
      {problem && <p role="alert" className="text-sm text-destructive">{problem}</p>}
      <ul className="divide-y rounded-2xl border">
        {(list?.people ?? []).map((p) => (
          <li key={p.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
            <div className="min-w-0">
              <p className="font-medium">{personLabel(p, lang)}</p>
              <p className="text-sm text-muted-foreground">
                {[p.isSelf ? "" : t(`family.relation.${p.relation}`), p.sex ? t(`family.sex.${p.sex}`) : "", ageText(p, lang)].filter(Boolean).join(" · ")}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Button size="sm" variant="outline" aria-expanded={trendsFor === p.id} onClick={() => setTrendsFor(trendsFor === p.id ? null : p.id)}>
                {trendsFor === p.id ? t("family.trends.hide") : t("family.trends.show")}
              </Button>
              <Button size="sm" variant="outline" onClick={() => setEditing(p)}>{t("family.manage.edit")}</Button>
              {!p.isSelf && (
                <>
                {removing === p.id ? (
                  <>
                    <span className="text-sm">{t("family.manage.removeSure", { name: p.displayName })}</span>
                    <Button size="sm" variant="destructive" onClick={() => void act(async () => { await api.removePerson(p.id); setRemoving(null); })}>{t("family.manage.confirm")}</Button>
                    <Button size="sm" variant="outline" onClick={() => setRemoving(null)}>{t("family.cancel")}</Button>
                  </>
                ) : (
                  <Button size="sm" variant="outline" onClick={() => setRemoving(p.id)}>{t("family.manage.remove")}</Button>
                )}
                </>
              )}
            </div>
            {trendsFor === p.id && (
              <div className="basis-full border-t pt-3">
                <PersonTrends personId={p.id} />
              </div>
            )}
          </li>
        ))}
      </ul>
      {list && list.slotsLeft > 0 ? (
        <Button variant="outline" onClick={() => setAdding(true)}>+ {t("family.add")}</Button>
      ) : list ? (
        <p className="text-sm text-muted-foreground">{t("family.limit", { n: list.maxOthers })}</p>
      ) : null}
      {editing && <EditPersonSheet person={editing} open onOpenChange={(o) => { if (!o) setEditing(null); }} />}
      <AddPersonSheet open={adding} onOpenChange={setAdding} onAdded={() => undefined} />
    </section>
  );
}
