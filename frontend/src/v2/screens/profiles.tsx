"use client";

import { m as motion } from "framer-motion";
import { Check, Pencil, Plus, Trash2, Users } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { isProfileLimit, patientApi } from "../lib/api";
import { MAX_PROFILES } from "../lib/constants";
import type { Profile } from "../lib/schemas";
import { useAccount } from "../state/account";
import { Avatar, Btn, Chip, Header, Modal, firstName, useToast } from "../ui/kit";

export const canAddProfile = (count: number): boolean => count < MAX_PROFILES;

/** "Who's using Rohini?" Everyone on the account (at most five, the owner included) in a Netflix-style picker. */
export function ProfilePicker() {
  const { profiles, choose } = useAccount();
  const router = useRouter();
  const [manage, setManage] = useState(false);
  const full = !canAddProfile(profiles.length);
  const pick = (p: Profile) => {
    if (manage) { router.push(`/profiles/edit?id=${encodeURIComponent(p.id)}`); return; }
    choose(p.id);
    router.replace("/new");
  };
  return (
    <div className="scroll" style={{ display: "flex", position: "relative" }}>
      <div className="hero-glow" />
      <div className="page col center" style={{ justifyContent: "center", gap: 28, minHeight: "100%", maxWidth: 760, position: "relative" }}>
        <div>
          <div className="eyebrow">{manage ? "Manage profiles" : "Profiles"}</div>
          <h1 className="h1" style={{ marginTop: 6, fontSize: "clamp(2.2rem,6vw,3.2rem)" }}>{manage ? "Edit a profile" : "Who's using Rohini?"}</h1>
        </div>
        <ul className="pgrid" style={{ listStyle: "none", padding: 0, margin: "0 auto" }}>
          {profiles.map((p, i) => (
            <li key={p.id} style={{ width: "100%", display: "flex" }}>
              <motion.button type="button" className="pcard" initial={{ opacity: 0, y: 18, scale: 0.9 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ delay: i * 0.07, type: "spring", damping: 18 }} whileTap={{ scale: 0.95 }} onClick={() => pick(p)} aria-label={`${p.name}${p.age !== null ? `, ${p.age}` : ""}, ${p.sex}${p.owner ? ", you" : ""}`}>
                <span style={{ position: "relative" }}>
                  <Avatar p={p} size="xl" />
                  {manage && <span className="ib editveil"><Pencil size={26} /></span>}
                </span>
                <span className="h3" style={{ fontSize: "1.1rem" }}>{firstName(p.name)}</span>
                <span className="xs muted">{p.age !== null ? `${p.age} · ` : ""}{p.sex}{p.owner ? " · You" : ""}</span>
              </motion.button>
            </li>
          ))}
          <li style={{ width: "100%", display: "flex" }}>
            <motion.button type="button" className="pcard add" disabled={full} initial={{ opacity: 0, y: 18 }} animate={{ opacity: full ? 0.55 : 1, y: 0 }} transition={{ delay: profiles.length * 0.07 }} onClick={() => router.push("/profiles/new")} aria-label={full ? "Add profile (unavailable: five profiles is the limit)" : "Add profile"} aria-describedby={full ? "limit-note" : undefined}>
              <span className="avatar xl"><Plus size={40} /></span>
              <span className="h3" style={{ fontSize: "1.1rem" }}>Add Profile</span>
              <span className="xs muted">{full ? "Limit reached" : `${profiles.length} of ${MAX_PROFILES} used`}</span>
            </motion.button>
          </li>
        </ul>
        {full && (
          <p id="limit-note" className="callout warn sm" style={{ maxWidth: 520, margin: "0 auto" }}>
            <Users size={18} style={{ flex: "none" }} />
            <span>Five profiles is the limit. One account holds five in total, including yours. To add someone new, remove a profile you no longer need first. Removing a profile deletes its reports and documents.</span>
          </p>
        )}
        <div className="col" style={{ alignItems: "center", gap: 6 }}>
          <Btn kind="ghost" onClick={() => setManage((m) => !m)}>{manage ? "Done" : "Manage profiles"}</Btn>
          <p className="xs faint">Each profile has its own records, reports and conversations. They are never mixed.</p>
        </div>
      </div>
    </div>
  );
}

const SEXES: Profile["sex"][] = ["Female", "Male", "Other"];

export function validateProfile(name: string, age: string): { name: string; age: string } {
  const n = Number(age);
  return {
    name: name.trim().length < 2 ? "Enter the person's full name." : name.trim().length > 40 ? "Use 40 characters or fewer." : "",
    age: !age || !Number.isInteger(n) || n < 0 || n > 120 ? "Enter an age between 0 and 120." : "",
  };
}

export function ProfileForm() {
  const params = useSearchParams();
  const id = params.get("id") ?? undefined;
  const { profiles, reloadProfiles } = useAccount();
  const router = useRouter();
  const toast = useToast();
  const existing = id ? profiles.find((p) => p.id === id) : undefined;
  const [name, setName] = useState(existing?.name ?? "");
  const [age, setAge] = useState(existing?.age != null ? String(existing.age) : "");
  const [sex, setSex] = useState<Profile["sex"]>(existing?.sex ?? "Female");
  const [touched, setTouched] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [del, setDel] = useState(false);
  const [permission, setPermission] = useState(false);
  const errs = validateProfile(name, age);
  const ok = !errs.name && !errs.age;
  const atLimit = !existing && !canAddProfile(profiles.length);

  const save = async () => {
    setTouched(true);
    if (!ok || busy || atLimit || (!existing && !permission)) return;
    setBusy(true); setErr("");
    try {
      if (existing) {
        await patientApi.updateProfile(existing.id, { name, age: Number(age), sex });
        toast("Profile updated");
      } else {
        const p = await patientApi.createProfile({ name, age: Number(age), sex });
        toast(`${firstName(p.name)} added`);
      }
      await reloadProfiles();
      router.replace("/profiles");
    } catch (e) {
      setErr(isProfileLimit(e) ? "Five profiles is the limit for one account." : "We couldn't save that. Please try again.");
      setBusy(false);
    }
  };

  if (id && !existing) return <div className="grow col"><Header title="Edit profile" back="/profiles" /><div className="page center muted" style={{ padding: 40 }}>That profile isn&apos;t available.</div></div>;
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title={existing ? "Edit profile" : "Add family member"} back="/profiles" />
      <div className="scroll"><form className="page col" style={{ maxWidth: 520, gap: 18 }} onSubmit={(e) => { e.preventDefault(); void save(); }}>
        <div className="row" style={{ justifyContent: "center", padding: 6 }}><Avatar p={{ name: name || "?", hue: existing?.hue ?? 168 }} size="xl" /></div>
        {atLimit && <div className="callout warn sm" role="alert"><Users size={18} style={{ flex: "none" }} />Five profiles is the limit for one account. Remove a profile you no longer need before adding someone new.</div>}
        <div className="field"><label htmlFor="pn">Full name</label><input id="pn" className="input" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Rohan Verma" autoComplete="off" aria-invalid={touched && !!errs.name} />{touched && errs.name && <span className="xs" style={{ color: "var(--danger)" }}>{errs.name}</span>}</div>
        <div className="field"><label htmlFor="pa">Age</label><input id="pa" className="input" inputMode="numeric" value={age} onChange={(e) => setAge(e.target.value.replace(/\D/g, "").slice(0, 3))} placeholder="Years" aria-invalid={touched && !!errs.age} />{touched && errs.age && <span className="xs" style={{ color: "var(--danger)" }}>{errs.age}</span>}</div>
        <div className="field"><span className="lbl" id="sexl">Sex</span><div className="seg" role="group" aria-labelledby="sexl">{SEXES.map((x) => <button type="button" key={x} aria-pressed={sex === x} onClick={() => setSex(x)}>{x}</button>)}</div></div>
        {!existing && (
          <button type="button" className="row cbrow" role="checkbox" aria-checked={permission} onClick={() => setPermission((v) => !v)}>
            <span className="check" aria-checked={permission}>{permission ? <Check size={16} /> : null}</span>
            <span>I have this person&apos;s permission to keep their health information in Rohini (or I am their parent or guardian).</span>
          </button>
        )}
        {touched && !existing && !permission && <span className="xs" style={{ color: "var(--danger)" }}>Please confirm you have their permission.</span>}
        {err && <p role="alert" className="xs" style={{ color: "var(--danger)" }}>{err}</p>}
        <div className="row wrap"><Btn type="submit" kind="gold" disabled={busy || atLimit}>{existing ? "Save changes" : "Add profile"}</Btn><Btn kind="quiet" onClick={() => router.push("/profiles")}>Cancel</Btn></div>
        {existing && (
          <div className="card flat col" style={{ borderColor: "color-mix(in srgb, var(--danger) 30%, var(--line))" }}>
            <h3 className="h3">Delete this profile</h3>
            {existing.owner ? <p className="muted sm">This is your own profile. It can&apos;t be deleted here. To remove it, delete your account in Settings.</p> : <><p className="muted sm">Permanently deletes {firstName(existing.name)}&apos;s reports, documents and conversations.</p><Btn kind="danger" onClick={() => setDel(true)}><Trash2 size={16} />Delete profile</Btn></>}
          </div>
        )}
      </form></div>
      {existing && <DeleteProfile p={existing} open={del} onClose={() => setDel(false)} onDone={async () => { await reloadProfiles(); router.replace("/profiles"); }} />}
    </div>
  );
}

/** Deleting asks for the person's first name, typed out. */
export function DeleteProfile({ p, open, onClose, onDone }: { p: Profile; open: boolean; onClose: () => void; onDone: () => Promise<void> }) {
  const toast = useToast();
  const [txt, setTxt] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const first = firstName(p.name);
  const matches = txt.trim().toLowerCase() === first.toLowerCase();
  return (
    <Modal open={open} onClose={onClose} title={`Delete ${first}'s profile?`}
      actions={<><Btn kind="quiet" onClick={onClose}>Keep profile</Btn><Btn kind="danger" disabled={!matches || busy || p.owner} onClick={async () => {
        setBusy(true); setErr("");
        try { await patientApi.deleteProfile(p.id); toast(`${first}'s profile deleted`); onClose(); await onDone(); } catch { setErr("We couldn't delete that profile. Please try again."); setBusy(false); }
      }}>Delete permanently</Btn></>}>
      <div className="callout danger">This removes every report, uploaded document and conversation for {first}. This cannot be undone.</div>
      <div className="field"><label htmlFor="cf">Type <b>{first}</b> to confirm</label><input id="cf" className="input" value={txt} onChange={(e) => setTxt(e.target.value)} autoComplete="off" /></div>
      {err && <p role="alert" className="xs" style={{ color: "var(--danger)" }}>{err}</p>}
    </Modal>
  );
}

export function FamilySettings() {
  const { profiles } = useAccount();
  const router = useRouter();
  const full = !canAddProfile(profiles.length);
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title="Family profiles" sub={`${profiles.length} of ${MAX_PROFILES} used`} back="/settings" />
      <div className="scroll"><div className="page col" style={{ gap: 14 }}>
        <div className="card flat">
          {profiles.map((p) => (
            <button type="button" key={p.id} className="li" onClick={() => router.push(`/profiles/edit?id=${encodeURIComponent(p.id)}`)}>
              <Avatar p={p} /><div className="grow"><div style={{ fontWeight: 600 }}>{p.name}</div><div className="xs muted">{p.age !== null ? `${p.age} · ` : ""}{p.sex}</div></div>
              {p.owner && <Chip tone="gold">You</Chip>}<Pencil size={16} className="faint" />
            </button>
          ))}
        </div>
        <div className="bar" role="progressbar" aria-valuenow={profiles.length} aria-valuemin={0} aria-valuemax={MAX_PROFILES} aria-label="Profiles used"><i style={{ width: `${(profiles.length / MAX_PROFILES) * 100}%` }} /></div>
        {full ? <div className="callout warn"><Users size={18} style={{ flex: "none" }} />You&apos;ve reached the five-profile limit. Remove a profile to add someone new.</div> : <Btn kind="gold" onClick={() => router.push("/profiles/new")}><Plus size={18} />Add family member</Btn>}
        <p className="xs faint">Reports, documents and conversations belong to exactly one profile. Access is enforced on the server, not just on this screen.</p>
      </div></div>
    </div>
  );
}
