"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import type { Lang } from "@/domain/case-report";
import type { ClinicSummary } from "@/domain/clinic";
import { tvc } from "@/i18n/visit-clinic-text";
import { inputClass, Message, Section, TAP } from "./parts";

export interface ProfileDraft {
  speciality: string;
  address: string;
  phone: string;
  languages: string;
  about: string;
}
const EMPTY: ProfileDraft = { speciality: "", address: "", phone: "", languages: "", about: "" };
const key = (pid: string) => `rohini.clinic-profile-draft.v1.${pid}`;

export function readProfileDraft(pid: string): ProfileDraft {
  try {
    const raw = window.localStorage.getItem(key(pid));
    return raw ? { ...EMPTY, ...(JSON.parse(raw) as Partial<ProfileDraft>) } : EMPTY;
  } catch {
    return EMPTY;
  }
}
export function saveProfileDraft(pid: string, d: ProfileDraft): void {
  try {
    window.localStorage.setItem(key(pid), JSON.stringify(d));
  } catch {
    /* storage blocked: the draft lasts for this page only */
  }
}

/** What a patient would read about this clinic. Plain text only; nothing here claims quality, a ranking or a result. */
export function ProfilePreview({ clinic, draft, lang }: { clinic: ClinicSummary; draft: ProfileDraft; lang: Lang }) {
  return (
    <div className="surface space-y-1 p-4" data-testid="profile-preview">
      <p className="font-heading text-xl text-ink">{clinic.label}</p>
      {draft.speciality && <p className="text-base">{draft.speciality}</p>}
      {draft.address && <p className="text-base text-muted-foreground">{draft.address}</p>}
      {draft.phone && <p className="text-base">{tvc("vc.pf.phone", {}, lang)}: {draft.phone}</p>}
      {draft.languages && <p className="text-base">{tvc("vc.pf.languages", {}, lang)}: {draft.languages}</p>}
      {draft.about && <p className="pt-1 text-base">{draft.about}</p>}
    </div>
  );
}

/**
 * CLINIC PROFILE. The name and code come from the registration. The server has no profile fields yet, so the extra
 * details are kept as a draft on this phone and the screen says so; the preview shows what patients will see once the
 * server can hold them.
 */
export function ClinicProfile({ clinic, lang }: { clinic: ClinicSummary; lang: Lang }) {
  const [draft, setDraft] = useState<ProfileDraft>(() => (typeof window === "undefined" ? EMPTY : readProfileDraft(clinic.id)));
  const [saved, setSaved] = useState(false);
  const field = (id: keyof ProfileDraft, label: string, long = false) => (
    <div className="space-y-1">
      <label htmlFor={`pf-${id}`} className="text-sm font-medium">{label}</label>
      {long ? (
        <textarea id={`pf-${id}`} rows={3} maxLength={300} value={draft[id]} onChange={(e) => { setSaved(false); setDraft({ ...draft, [id]: e.target.value }); }} className="block w-full rounded-xl border bg-card px-3 py-2 text-base" />
      ) : (
        <input id={`pf-${id}`} value={draft[id]} maxLength={120} onChange={(e) => { setSaved(false); setDraft({ ...draft, [id]: e.target.value }); }} className={inputClass} />
      )}
    </div>
  );
  return (
    <div className="space-y-6" data-testid="profile">
      <div className="space-y-1">
        <label htmlFor="pf-name" className="text-sm font-medium">{tvc("vc.pf.name", {}, lang)}</label>
        <input id="pf-name" value={clinic.label} readOnly className={`${inputClass} bg-secondary`} />
        <p className="text-sm text-muted-foreground">{tvc("vc.pf.nameNote", {}, lang)}</p>
      </div>
      <p className="rounded-lg bg-secondary px-3 py-2" data-testid="profile-code">
        <span className="text-sm text-muted-foreground">{tvc("vc.pf.code", {}, lang)}: </span>
        <span className="font-mono text-lg font-bold tracking-widest">{clinic.code}</span>
      </p>
      {field("speciality", tvc("vc.pf.speciality", {}, lang))}
      {field("address", tvc("vc.pf.address", {}, lang))}
      {field("phone", tvc("vc.pf.phone", {}, lang))}
      {field("languages", tvc("vc.pf.languages", {}, lang))}
      {field("about", tvc("vc.pf.about", {}, lang), true)}
      <Message kind="ok">{tvc("vc.pf.draftNote", {}, lang)}</Message>
      <Button className={TAP} onClick={() => { saveProfileDraft(clinic.id, draft); setSaved(true); }}>{tvc("vc.save", {}, lang)}</Button>
      {saved && <Message kind="ok">{tvc("vc.saved", {}, lang)}</Message>}
      <Section title={tvc("vc.pf.preview", {}, lang)} id="vc-pf-preview">
        <ProfilePreview clinic={clinic} draft={draft} lang={lang} />
      </Section>
    </div>
  );
}
