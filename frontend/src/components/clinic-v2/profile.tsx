"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { LoadingState } from "@/components/medical/states";
import type { Lang } from "@/domain/case-report";
import type { ClinicSummary } from "@/domain/clinic";
import type { ClinicProfileData } from "@/domain/visit-clinic";
import { visitClinicApi } from "@/lib/api/visit-clinic";
import { useQuery } from "@/lib/use-query";
import { tvc } from "@/i18n/visit-clinic-text";
import { errorKey, inputClass, Message, Section, TAP } from "./parts";

/** The form's text fields: the languages are one comma-separated line on screen and a short list on the wire. */
export interface ProfileForm {
  speciality: string;
  address: string;
  phone: string;
  languages: string;
  about: string;
}
const EMPTY: ProfileForm = { speciality: "", address: "", phone: "", languages: "", about: "" };

export const formFromProfile = (p: ClinicProfileData): ProfileForm => ({
  speciality: p.speciality ?? "",
  address: p.address ?? "",
  phone: p.phone ?? "",
  languages: p.languages.join(", "),
  about: p.description ?? "",
});
export const profileFromForm = (f: ProfileForm): ClinicProfileData => ({
  speciality: f.speciality.trim() || undefined,
  address: f.address.trim() || undefined,
  phone: f.phone.trim() || undefined,
  languages: f.languages.split(",").map((l) => l.trim()).filter(Boolean).slice(0, 8),
  description: f.about.trim() || undefined,
});

/** What a patient reads about this clinic. Plain text only; nothing here claims quality, a ranking or a result. */
export function ProfilePreview({ clinic, form, lang }: { clinic: ClinicSummary; form: ProfileForm; lang: Lang }) {
  return (
    <div className="surface space-y-1 p-4" data-testid="profile-preview">
      <p className="font-heading text-xl text-ink">{clinic.label}</p>
      {form.speciality && <p className="text-base">{form.speciality}</p>}
      {form.address && <p className="text-base text-muted-foreground">{form.address}</p>}
      {form.phone && <p className="text-base">{tvc("vc.pf.phone", {}, lang)}: {form.phone}</p>}
      {form.languages && <p className="text-base">{tvc("vc.pf.languages", {}, lang)}: {form.languages}</p>}
      {form.about && <p className="pt-1 text-base">{form.about}</p>}
    </div>
  );
}

/**
 * CLINIC PROFILE, stored on the server. The name and code come from the registration. An owner edits the speciality,
 * address, phone, languages and short description; other members read them. Patients see the speciality and the address
 * on the doctor list and the address once a visit is confirmed.
 */
export function ClinicProfile({ clinic, lang, canEdit = true }: { clinic: ClinicSummary; lang: Lang; canEdit?: boolean }) {
  const stored = useQuery(`vc-profile:${clinic.id}`, () => visitClinicApi.getProfile(clinic.id));
  const [form, setForm] = useState<ProfileForm>(EMPTY);
  const [loaded, setLoaded] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    // Fill the form once, when the stored profile arrives; later edits are the person's own.
    if (stored.data && !loaded) {
      setForm(formFromProfile(stored.data));
      setLoaded(true);
    }
  }, [stored.data, loaded]);
  if (!loaded) return stored.status === "error" ? <Message kind="error">{tvc("vc.err.generic", {}, lang)}</Message> : <LoadingState rows={3} />;

  const field = (id: keyof ProfileForm, label: string, long = false, hint?: string) => (
    <div className="space-y-1">
      <label htmlFor={`pf-${id}`} className="text-sm font-medium">{label}</label>
      {long ? (
        <textarea id={`pf-${id}`} rows={3} maxLength={300} readOnly={!canEdit} value={form[id]} onChange={(e) => { setSaved(false); setForm({ ...form, [id]: e.target.value }); }} className="block w-full rounded-xl border bg-card px-3 py-2 text-base" />
      ) : (
        <input id={`pf-${id}`} value={form[id]} readOnly={!canEdit} maxLength={id === "address" ? 200 : id === "speciality" ? 80 : 120} onChange={(e) => { setSaved(false); setForm({ ...form, [id]: e.target.value }); }} className={inputClass} />
      )}
      {hint && <p className="text-sm text-muted-foreground">{hint}</p>}
    </div>
  );
  const save = async () => {
    setError(null);
    try {
      await visitClinicApi.putProfile(clinic.id, profileFromForm(form));
      setSaved(true);
      stored.reload();
    } catch (e) {
      setSaved(false);
      setError(tvc(errorKey(e) === "vc.err.generic" ? "vc.pf.saveFail" : errorKey(e), {}, lang));
    }
  };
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
      {field("languages", tvc("vc.pf.languages", {}, lang), false, tvc("vc.pf.languagesHint", {}, lang))}
      {field("about", tvc("vc.pf.about", {}, lang), true)}
      <Message kind="ok">{tvc("vc.pf.patientsSee", {}, lang)}</Message>
      {canEdit ? (
        <Button className={TAP} onClick={() => void save()}>{tvc("vc.save", {}, lang)}</Button>
      ) : (
        <p className="text-sm text-muted-foreground" data-testid="profile-owner-only">{tvc("vc.pf.ownerOnly", {}, lang)}</p>
      )}
      {saved && <Message kind="ok">{tvc("vc.saved", {}, lang)}</Message>}
      {error && <Message kind="error">{error}</Message>}
      <Section title={tvc("vc.pf.preview", {}, lang)} id="vc-pf-preview">
        <ProfilePreview clinic={clinic} form={form} lang={lang} />
      </Section>
    </div>
  );
}
