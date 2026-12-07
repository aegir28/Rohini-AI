"use client";
/* eslint-disable react/no-unescaped-entities */
import { motion } from "framer-motion";
import { Pencil, Plus, Trash2, Users } from "lucide-react";
import { useState } from "react";
import { MAX_PROFILES, SAMPLE_PROFILES } from "../_lib/data";
import { useApp } from "../_lib/store";
import type { Profile, Sex } from "../_lib/types";
import { Avatar, Btn, Chip, Header, Modal, Sheet } from "../_ui/kit";

export function ProfilePicker() {
  const { s, switchProfile, go } = useApp();
  const [manage, setManage] = useState(false);
  const [limit, setLimit] = useState(false);
  const full = s.profiles.length >= MAX_PROFILES;
  const choose = (p: Profile) => { if (manage) { go(`profile-edit/${p.id}`); return; } switchProfile(p.id); go("home"); };
  return (
    <div className="scroll" style={{ display: "flex", position: "relative" }}>
      <div className="hero-glow" />
      <div className="page col center" style={{ justifyContent: "center", gap: 28, minHeight: "100%", maxWidth: 760, position: "relative" }}>
        <div>
          <div className="eyebrow">{manage ? "Manage profiles" : "Profiles"}</div>
          <h1 className="h1" style={{ marginTop: 6, fontSize: "clamp(2.2rem,6vw,3.2rem)" }}>{manage ? "Edit a profile" : "Who's using Rohini?"}</h1>
        </div>
        <div className="pgrid">
          {s.profiles.map((p, i) => (
            <motion.button key={p.id} className="pcard" initial={{ opacity: 0, y: 18, scale: 0.9 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ delay: i * 0.07, type: "spring", damping: 18 }} whileTap={{ scale: 0.95 }} onClick={() => choose(p)} aria-label={`${p.name}, ${p.age}, ${p.sex}`}>
              <span style={{ position: "relative" }}>
                <Avatar p={p} size="xl" />
                {manage && <span className="ib" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", background: "rgba(0,0,0,.5)", borderRadius: 26, color: "#fff" }}><Pencil size={26} /></span>}
              </span>
              <span className="h3" style={{ fontSize: "1.1rem" }}>{p.name.split(" ")[0]}</span>
              <span className="xs muted">{p.age} · {p.sex}{p.owner ? " · You" : ""}</span>
            </motion.button>
          ))}
          <motion.button className="pcard add" initial={{ opacity: 0, y: 18 }} animate={{ opacity: full ? 0.6 : 1, y: 0 }} transition={{ delay: s.profiles.length * 0.07 }} onClick={() => (full ? setLimit(true) : go("profile-add"))} aria-label="Add profile" aria-disabled={full}>
            <span className="avatar xl"><Plus size={40} /></span>
            <span className="h3" style={{ fontSize: "1.1rem" }}>Add Profile</span>
            <span className="xs muted">{full ? "Limit reached" : `${s.profiles.length} of ${MAX_PROFILES} used`}</span>
          </motion.button>
        </div>
        <div className="col" style={{ alignItems: "center", gap: 6 }}>
          <Btn kind="ghost" onClick={() => setManage((m) => !m)}>{manage ? "Done" : "Manage profiles"}</Btn>
          <p className="xs faint">Each profile has its own records, reports and conversations. They are never mixed.</p>
        </div>
      </div>
      <Sheet open={limit} onClose={() => setLimit(false)} label="Profile limit" mid>
        <h2 className="h2">Five profiles is the limit</h2>
        <p className="muted" style={{ margin: "8px 0 16px" }}>One account can hold five profiles in total, including yours. To add someone new, remove a profile you no longer need first. Removing a profile deletes its reports and documents.</p>
        <div className="row wrap"><Btn kind="gold" onClick={() => { setLimit(false); setManage(true); }}>Manage profiles</Btn><Btn kind="quiet" onClick={() => setLimit(false)}>Close</Btn></div>
      </Sheet>
    </div>
  );
}

export function ProfileForm({ id }: { id?: string }) {
  const { s, addProfile, editProfile, go, toast, back } = useApp();
  const existing = id ? s.profiles.find((p) => p.id === id) : undefined;
  const [name, setName] = useState(existing?.name ?? "");
  const [age, setAge] = useState(existing ? String(existing.age) : "");
  const [sex, setSex] = useState<Sex>(existing?.sex ?? "Female");
  const [del, setDel] = useState(false);
  const n = Number(age);
  const err = { name: name.trim().length < 2 ? "Enter the person's full name." : "", age: !age || !Number.isInteger(n) || n < 0 || n > 120 ? "Enter an age between 0 and 120." : "" };
  const ok = !err.name && !err.age;
  const [touched, setTouched] = useState(false);
  const used = new Set(s.profiles.map((p) => p.id));
  const suggestions = SAMPLE_PROFILES.filter((p) => !used.has(p.id));
  const save = () => {
    setTouched(true); if (!ok) return;
    if (existing) { editProfile(existing.id, { name: name.trim(), age: n, sex }); toast("Profile updated"); back(); }
    else { const nid = addProfile({ name: name.trim(), age: n, sex }); if (!nid) { toast("Profile limit reached"); return; } toast(`${name.trim().split(" ")[0]} added`); go("profiles", { replace: true }); void nid; }
  };
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title={existing ? "Edit profile" : "Add family member"} back="profiles" />
      <div className="scroll"><div className="page col" style={{ maxWidth: 520, gap: 18 }}>
        <div className="row" style={{ justifyContent: "center", padding: 6 }}><Avatar p={{ name: name || "?", hue: existing?.hue ?? 168 }} size="xl" /></div>
        <div className="field"><label htmlFor="pn">Full name</label><input id="pn" className="input" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Rohan Verma" autoComplete="off" />{touched && err.name && <span className="xs" style={{ color: "var(--danger)" }}>{err.name}</span>}</div>
        <div className="field"><label htmlFor="pa">Age</label><input id="pa" className="input" inputMode="numeric" value={age} onChange={(e) => setAge(e.target.value.replace(/\D/g, "").slice(0, 3))} placeholder="Years" />{touched && err.age && <span className="xs" style={{ color: "var(--danger)" }}>{err.age}</span>}</div>
        <div className="field"><label>Sex</label><div className="seg" role="group" aria-label="Sex">{(["Female", "Male", "Other"] as Sex[]).map((x) => <button key={x} aria-pressed={sex === x} onClick={() => setSex(x)}>{x}</button>)}</div></div>
        {!existing && suggestions.length > 0 && (
          <div className="callout dashed col" style={{ gap: 8 }}><span className="xs muted">Prototype shortcut — fill with a fictional person:</span>
            <div className="row wrap">{suggestions.map((p) => <button key={p.id} className="chip" onClick={() => { setName(p.name); setAge(String(p.age)); setSex(p.sex); }}>{p.name}</button>)}</div></div>
        )}
        <div className="row wrap"><Btn kind="gold" onClick={save}>{existing ? "Save changes" : "Add profile"}</Btn><Btn kind="quiet" onClick={back}>Cancel</Btn></div>
        {existing && (
          <div className="card flat col" style={{ borderColor: "color-mix(in srgb, var(--danger) 30%, var(--line))" }}>
            <h3 className="h3">Delete this profile</h3>
            {existing.owner ? <p className="muted sm">This is your own profile. It can't be deleted here — to remove it, delete your account in Settings.</p> : <><p className="muted sm">Permanently deletes {existing.name.split(" ")[0]}'s reports, documents and conversations.</p><Btn kind="danger" onClick={() => setDel(true)}><Trash2 size={16} />Delete profile</Btn></>}
          </div>
        )}
      </div></div>
      {existing && <DeleteProfile p={existing} open={del} onClose={() => setDel(false)} after={() => go("profiles", { replace: true })} />}
    </div>
  );
}

export function DeleteProfile({ p, open, onClose, after }: { p: Profile; open: boolean; onClose: () => void; after: () => void }) {
  const { s, deleteProfile, toast } = useApp();
  const [txt, setTxt] = useState("");
  const count = s.cases.filter((c) => c.profileId === p.id).length;
  const first = p.name.split(" ")[0];
  return (
    <Modal open={open} onClose={onClose} title={`Delete ${first}'s profile?`}
      actions={<><Btn kind="quiet" onClick={onClose}>Keep profile</Btn><Btn kind="danger" disabled={txt.trim().toLowerCase() !== first.toLowerCase()} onClick={() => { deleteProfile(p.id); toast(`${first}'s profile deleted`); onClose(); after(); }}>Delete permanently</Btn></>}>
      <div className="callout danger">This removes {count} report{count === 1 ? "" : "s"}, all uploaded documents and every conversation for {first}. This cannot be undone.</div>
      <div className="field"><label htmlFor="cf">Type <b>{first}</b> to confirm</label><input id="cf" className="input" value={txt} onChange={(e) => setTxt(e.target.value)} autoComplete="off" /></div>
    </Modal>
  );
}

export function FamilyManage() {
  const { s, go } = useApp();
  const full = s.profiles.length >= MAX_PROFILES;
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title="Family profiles" sub={`${s.profiles.length} of ${MAX_PROFILES} used`} back="settings" />
      <div className="scroll"><div className="page col" style={{ gap: 14 }}>
        <div className="card flat">
          {s.profiles.map((p) => (
            <button key={p.id} className="li" onClick={() => go(`profile-edit/${p.id}`)}>
              <Avatar p={p} /><div className="grow"><div style={{ fontWeight: 600 }}>{p.name}</div><div className="xs muted">{p.age} · {p.sex} · {s.cases.filter((c) => c.profileId === p.id).length} reports</div></div>
              {p.owner && <Chip tone="gold">You</Chip>}<Pencil size={16} className="faint" />
            </button>
          ))}
        </div>
        <div className="bar"><i style={{ width: `${(s.profiles.length / MAX_PROFILES) * 100}%` }} /></div>
        {full ? <div className="callout warn"><Users size={18} style={{ flex: "none" }} />You've reached the five-profile limit. Remove a profile to add someone new.</div> : <Btn kind="gold" onClick={() => go("profile-add")}><Plus size={18} />Add family member</Btn>}
        <p className="xs faint">Reports, documents and conversations belong to exactly one profile. Access is enforced on the server, not just on this screen.</p>
      </div></div>
    </div>
  );
}
