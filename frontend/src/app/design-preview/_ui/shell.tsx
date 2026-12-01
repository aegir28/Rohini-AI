"use client";
/* eslint-disable react/no-unescaped-entities */
import { Check, ChevronDown, CirclePlus, FileText, Menu, Plus, Settings, Users, Wallet } from "lucide-react";
import { type ReactNode, useState } from "react";
import { MAX_PROFILES } from "../_lib/data";
import { useApp } from "../_lib/store";
import { Avatar, Btn, Sheet, Wordmark } from "./kit";


export function ProfileSwitcher() {
  const { s, active, switchProfile, go, toast } = useApp();
  const [open, setOpen] = useState(false);
  if (!active) return null;
  return (
    <>
      <button className="row" onClick={() => setOpen(true)} aria-haspopup="dialog" aria-label={`Active profile ${active.name}. Switch profile`} style={{ padding: "5px 12px 5px 5px", borderRadius: 99, background: "var(--surface2)", border: "1px solid var(--line)", minHeight: 44 }}>
        <Avatar p={active} size="sm" /><span style={{ fontWeight: 600, fontSize: ".92rem" }}>{active.name.split(" ")[0]}</span><ChevronDown size={16} className="faint" />
      </button>
      <Sheet open={open} onClose={() => setOpen(false)} label="Switch profile">
        <h2 className="h2" style={{ marginBottom: 6 }}>Switch profile</h2>
        <p className="xs muted" style={{ marginBottom: 8 }}>Everything on screen — reports, documents, conversations — belongs to the selected person only.</p>
        {s.profiles.map((p) => (
          <button key={p.id} className="li" onClick={() => { if (p.id !== active.id) { switchProfile(p.id); toast(`Now viewing ${p.name.split(" ")[0]}'s records`); } setOpen(false); }}>
            <Avatar p={p} /><div className="grow"><div style={{ fontWeight: 600 }}>{p.name}</div><div className="xs muted">{p.age} · {p.sex}</div></div>{p.id === active.id && <Check className="teal" />}
          </button>
        ))}
        <div className="row wrap" style={{ marginTop: 12 }}>
          {s.profiles.length < MAX_PROFILES ? <Btn kind="ghost" onClick={() => { setOpen(false); go("profile-add"); }}><Plus size={16} />Add profile</Btn> : <span className="xs muted">Five of five profiles used.</span>}
          <Btn kind="quiet" onClick={() => { setOpen(false); go("profiles"); }}><Users size={16} />All profiles</Btn>
        </div>
      </Sheet>
    </>
  );
}

const TITLES: Record<string, string> = { chat: "New case", home: "New case", cases: "Past reports", credits: "Reports & credits", settings: "Settings" };

/** Chat-first shell: one slim bar (menu, title, reports left, profile) and the page. No dashboard, no tabs. */
export function AppShell({ route, children, detail }: { route: string; children: ReactNode; bare?: boolean; detail?: boolean }) {
  const { go, s, profileCases } = useApp();
  const [menu, setMenu] = useState(false);
  const root = route.split("/")[0];
  const nav = (r: string) => { setMenu(false); go(r); };
  return (
    <div className="shell">
      <div className="main">
        {!detail && (
          <div className="topbar">
            <button className="ib" aria-label="Menu" onClick={() => setMenu(true)}><Menu size={22} /></button>
            <span className="grow"><span className="h3 serif" style={{ fontSize: "1.25rem" }}>{TITLES[root] ?? ""}</span></span>
            <button className="chip gold" onClick={() => go("credits")} aria-label={`${s.credits} reports available`}><Wallet size={13} />{s.credits}</button>
            <ProfileSwitcher />
          </div>
        )}
        {children}
      </div>
      <Sheet open={menu} onClose={() => setMenu(false)} label="Menu">
        <div className="row" style={{ marginBottom: 10 }}><Wordmark size={20} /></div>
        <Btn kind="gold" block onClick={() => nav("chat")}><CirclePlus size={18} />New case</Btn>
        <div className="eyebrow" style={{ margin: "16px 0 4px" }}>Past reports</div>
        {profileCases.length === 0 ? <p className="muted sm">None yet for this profile.</p> : profileCases.slice(0, 5).map((c) => (
          <button key={c.id} className="li" onClick={() => nav(c.status === "ready" ? `report/${c.id}` : `analysis/${c.id}`)}><FileText size={18} className="teal" /><span className="grow clamp2">{c.title}</span>{c.status === "processing" && <span className="chip gold">In progress</span>}</button>
        ))}
        {profileCases.length > 5 && <button className="li" onClick={() => nav("cases")}><span className="grow">See all</span></button>}
        <div className="divider" style={{ margin: "10px 0" }} />
        <button className="li" onClick={() => nav("credits")}><Wallet size={18} className="teal" /><span className="grow">Reports & credits</span><span className="chip gold">{s.credits}</span></button>
        <button className="li" onClick={() => nav("settings")}><Settings size={18} className="teal" /><span className="grow">Settings</span></button>
      </Sheet>
    </div>
  );
}
