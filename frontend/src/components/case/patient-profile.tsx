"use client";

import { useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { defaultHttpClient } from "@/lib/api/http";
import { fetchMe, updatePatientProfile } from "@/lib/api/http/me";
import type { AgeGroup, Sex } from "@/domain/types";

const groups: AgeGroup[] = ["unknown", "newborn", "infant", "child", "adolescent", "adult", "older_adult"];

export function PatientProfile() {
  const [years, setYears] = useState("");
  const [months, setMonths] = useState("");
  const [group, setGroup] = useState<AgeGroup>("unknown");
  const [sex, setSex] = useState<Sex | "">("");
  const [state, setState] = useState<"loading" | "idle" | "saving" | "saved" | "error">("loading");
  const client = useMemo(() => defaultHttpClient(), []);

  useEffect(() => { void fetchMe(client).then((value) => { setYears(value.patientAgeYears?.toString() ?? ""); setMonths(value.patientAgeMonths?.toString() ?? ""); setGroup((value.patientAgeGroup as AgeGroup) ?? "unknown"); setSex((value.patientSex as Sex) ?? ""); setState("idle"); }).catch(() => setState("error")); }, [client]);

  const save = async () => {
    setState("saving");
    try {
      await updatePatientProfile(client, { patientAgeYears: years === "" ? undefined : Number(years), patientAgeMonths: months === "" ? undefined : Number(months), patientAgeGroup: group, patientSex: sex || undefined });
      setState("saved");
    } catch { setState("error"); }
  };

  return <section aria-labelledby="patient-profile" className="space-y-4 rounded-2xl border p-5">
    <div><h2 id="patient-profile" className="text-xl">Patient details</h2><p className="text-sm text-muted-foreground">Optional defaults for new cases. You can skip this and edit it later.</p></div>
    {state === "loading" ? <p role="status">Loading your saved details…</p> : <>
      {state === "error" && <p role="alert" className="text-sm text-destructive">We couldn&apos;t save these details. Your existing information is unchanged.</p>}
      <div className="flex flex-wrap items-end gap-3">
        <div className="space-y-1"><Label htmlFor="profile-years">Years</Label><Input id="profile-years" type="number" min={0} max={120} value={years} onChange={(e) => setYears(e.target.value)} className="w-24" /></div>
        <div className="space-y-1"><Label htmlFor="profile-months">Months</Label><Input id="profile-months" type="number" min={0} max={11} value={months} onChange={(e) => setMonths(e.target.value)} className="w-20" /></div>
        <div className="space-y-1"><Label htmlFor="profile-group">Age group</Label><select id="profile-group" value={group} onChange={(e) => setGroup(e.target.value as AgeGroup)} className="h-10 rounded-lg border bg-background px-3"><option value="unknown">Unknown / approximate</option>{groups.filter((item) => item !== "unknown").map((item) => <option key={item} value={item}>{item.replace("_", " ")}</option>)}</select></div>
        <div className="space-y-1"><Label htmlFor="profile-sex">Sex</Label><select id="profile-sex" value={sex} onChange={(e) => setSex(e.target.value as Sex | "")} className="h-10 rounded-lg border bg-background px-3"><option value="">Not specified</option><option value="F">Female</option><option value="M">Male</option><option value="X">Another sex</option></select></div>
      </div>
      <div className="flex items-center gap-3"><Button onClick={() => void save()} disabled={state === "saving"}>{state === "saving" ? "Saving…" : "Save details"}</Button>{state === "saved" && <span role="status" className="text-sm text-muted-foreground">Saved for future cases.</span>}</div>
    </>}
  </section>;
}
