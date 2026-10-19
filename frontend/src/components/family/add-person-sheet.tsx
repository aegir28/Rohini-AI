"use client";

import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import type { Person, Sex } from "@/domain/types";
import { familyChanged } from "@/features/family/hooks";
import { useUiLang } from "@/features/family/language";
import { api } from "@/lib/api";
import { FAMILY_CONSENT_VERSION, tf } from "@/i18n/family-text";
import { cn } from "@/lib/utils";

const RELATIONS = ["parent", "spouse", "child", "sibling", "other"] as const;
const SEXES: Sex[] = ["F", "M", "X"];
const PREGNANCY = ["pregnant", "not_pregnant", "unknown"] as const;
type Relation = (typeof RELATIONS)[number];

/** Whole years old on a date (an adult needs a permission tick, a minor a parent-or-guardian tick). */
export function isMinor(ageYears: number | null, dob: string): boolean {
  if (dob) {
    const born = new Date(dob);
    if (!Number.isNaN(born.getTime())) {
      const now = new Date();
      let years = now.getFullYear() - born.getFullYear();
      if (now.getMonth() < born.getMonth() || (now.getMonth() === born.getMonth() && now.getDate() < born.getDate())) years -= 1;
      return years < 18;
    }
  }
  return ageYears !== null && ageYears < 18;
}

/**
 * A small sheet to add someone: name, who they are, age or date of birth, sex, and the tick that says the person adding
 * them may share their health information (for a child, that they are the parent or guardian). Nothing is sent until the
 * tick is given, and the tick's wording version is stored with the time.
 */
export function AddPersonSheet({ open, onOpenChange, onAdded }: { open: boolean; onOpenChange: (open: boolean) => void; onAdded: (p: Person) => void }) {
  const lang = useUiLang();
  const ids = { name: useId(), age: useId(), months: useId(), dob: useId() };
  const [name, setName] = useState("");
  const [relation, setRelation] = useState<Relation>("parent");
  const [useDob, setUseDob] = useState(false);
  const [age, setAge] = useState("");
  const [months, setMonths] = useState("");
  const [dob, setDob] = useState("");
  const [sex, setSex] = useState<Sex | null>(null);
  const [pregnancy, setPregnancy] = useState<(typeof PREGNANCY)[number] | null>(null);
  const [consent, setConsent] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const ageNum = age === "" ? null : Number(age);
  const minor = isMinor(useDob ? null : ageNum, useDob ? dob : "");
  const t = (key: string, vars?: Record<string, string | number>) => tf(key, vars, lang);

  const reset = () => {
    setName(""); setRelation("parent"); setUseDob(false); setAge(""); setMonths(""); setDob(""); setSex(null); setPregnancy(null); setConsent(false); setProblem(null);
  };

  const submit = async () => {
    if (!name.trim()) return setProblem(t("family.needName"));
    const haveAge = useDob ? /^\d{4}-\d{2}-\d{2}$/.test(dob) : ageNum !== null && Number.isInteger(ageNum) && ageNum >= 0 && ageNum <= 120;
    if (!haveAge) return setProblem(t("family.needAge"));
    if (!sex) return setProblem(t("family.needSex"));
    if (!consent) return setProblem(t("family.needConsent"));
    setBusy(true);
    setProblem(null);
    try {
      const monthsNum = months === "" ? undefined : Number(months);
      const person = await api.addPerson({
        displayName: name.trim(),
        relation,
        sex,
        ...(useDob ? { dateOfBirth: dob } : { ageYears: ageNum ?? 0, ...(monthsNum !== undefined && Number.isInteger(monthsNum) ? { ageMonths: monthsNum } : {}) }),
        ...(pregnancy && sex !== "M" ? { pregnancyStatus: pregnancy } : {}),
        consentVersion: FAMILY_CONSENT_VERSION,
      });
      familyChanged();
      reset();
      onOpenChange(false);
      onAdded(person);
    } catch {
      setProblem(t("family.failed"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet open={open} onOpenChange={(o) => { if (!o) setProblem(null); onOpenChange(o); }}>
      <SheetContent side="bottom" className="max-h-[92dvh] overflow-y-auto rounded-t-3xl px-5 pb-8 sm:mx-auto sm:max-w-lg" data-testid="add-person-sheet">
        <SheetHeader>
          <SheetTitle className="font-heading text-xl">{t("family.addTitle")}</SheetTitle>
          <SheetDescription>{t("family.addIntro")}</SheetDescription>
        </SheetHeader>
        <div className="mt-4 space-y-5">
          <div className="space-y-1.5">
            <Label htmlFor={ids.name}>{t("family.name")}</Label>
            <Input id={ids.name} value={name} maxLength={40} onChange={(e) => setName(e.target.value)} autoComplete="off" />
          </div>
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">{t("family.relation")}</legend>
            <div className="flex flex-wrap gap-2">
              {RELATIONS.map((r) => (
                <button key={r} type="button" aria-pressed={relation === r} onClick={() => setRelation(r)}
                  className={cn("rounded-full border px-4 py-2 text-sm", relation === r ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-secondary")}>
                  {t(`family.relation.${r}`)}
                </button>
              ))}
            </div>
          </fieldset>
          <div className="space-y-2">
            {useDob ? (
              <div className="space-y-1.5">
                <Label htmlFor={ids.dob}>{t("family.dob")}</Label>
                <Input id={ids.dob} type="date" value={dob} onChange={(e) => setDob(e.target.value)} className="w-48" />
              </div>
            ) : (
              <div className="flex flex-wrap gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor={ids.age}>{t("family.age")}</Label>
                  <Input id={ids.age} type="number" inputMode="numeric" min={0} max={120} value={age} onChange={(e) => setAge(e.target.value)} className="w-28" />
                </div>
                {ageNum !== null && ageNum < 2 && (
                  <div className="space-y-1.5">
                    <Label htmlFor={ids.months}>{t("family.months")}</Label>
                    <Input id={ids.months} type="number" inputMode="numeric" min={0} max={11} value={months} onChange={(e) => setMonths(e.target.value)} className="w-28" />
                  </div>
                )}
              </div>
            )}
            <button type="button" className="text-sm text-primary underline underline-offset-4" onClick={() => setUseDob((v) => !v)}>
              {useDob ? t("family.useAge") : t("family.useDob")}
            </button>
          </div>
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">{t("family.sex")}</legend>
            <div role="radiogroup" aria-label={t("family.sex")} className="flex gap-2">
              {SEXES.map((s) => (
                <button key={s} type="button" role="radio" aria-checked={sex === s} onClick={() => setSex(s)}
                  className={cn("rounded-full border px-4 py-2 text-sm", sex === s ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-secondary")}>
                  {t(`family.sex.${s}`)}
                </button>
              ))}
            </div>
          </fieldset>
          {sex && sex !== "M" && (
            <fieldset className="space-y-2">
              <legend className="text-sm font-medium">{t("family.pregnancy")}</legend>
              <div role="radiogroup" aria-label={t("family.pregnancy")} className="flex flex-wrap gap-2">
                {PREGNANCY.map((p) => (
                  <button key={p} type="button" role="radio" aria-checked={pregnancy === p} onClick={() => setPregnancy(p)}
                    className={cn("rounded-full border px-4 py-2 text-sm", pregnancy === p ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-secondary")}>
                    {t(`family.pregnancy.${p}`)}
                  </button>
                ))}
              </div>
            </fieldset>
          )}
          <Label className="flex cursor-pointer items-start gap-3 rounded-2xl border bg-card p-4 text-sm font-normal leading-relaxed">
            <Checkbox checked={consent} onCheckedChange={(v) => setConsent(v === true)} className="mt-0.5" />
            <span>{t(minor ? "family.consent.guardian" : "family.consent.permission")}</span>
          </Label>
          {problem && <p role="alert" className="text-sm font-medium text-destructive">{problem}</p>}
          <div className="flex gap-3">
            <Button type="button" size="lg" className="h-12 flex-1 rounded-2xl" onClick={() => void submit()} disabled={busy}>
              {busy ? t("family.saving") : t("family.save")}
            </Button>
            <Button type="button" size="lg" variant="outline" className="h-12 rounded-2xl" onClick={() => onOpenChange(false)}>{t("family.cancel")}</Button>
          </div>
        </div>
      </SheetContent>
    </Sheet>
  );
}
