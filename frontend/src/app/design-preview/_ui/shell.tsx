"use client";
/* eslint-disable react/no-unescaped-entities */
import { BookHeart, Check, ChevronDown, CirclePlus, Home, Bell, FolderOpen, MapPin, Pill, CalendarDays, Wallet, Settings, MessagesSquare, Users, Plus } from "lucide-react";
import { type ReactNode, useState } from "react";
import { MAX_PROFILES } from "../_lib/data";
import { useApp } from "../_lib/store";
import { Avatar, Btn, Sheet, Wordmark } from "./kit";

const NAV = [
  { r: "home", l: "Home", i: Home },
  { r: "cases", l: "My cases", i: FolderOpen },
  { r: "book", l: "Health Book", i: BookHeart },
  { r: "meds", l: "Medications", i: Pill },
  { r: "appts", l: "Appointments", i: CalendarDays },
  { r: "nearby", l: "Nearby care", i: MapPin },
  { r: "second", l: "Second opinion", i: MessagesSquare },
  { r: "credits", l: "Reports & credits", i: Wallet },
  { r: "settings", l: "Settings", i: Settings },
];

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

export function Bell_() {
  const { s, go } = useApp();
  const n = s.notices.filter((x) => !x.read).length;
  return (
    <button className="ib" aria-label={`Notifications${n ? `, ${n} unread` : ""}`} onClick={() => go("notifications")} style={{ position: "relative" }}>
      <Bell size={22} />{n > 0 && <span style={{ position: "absolute", top: 8, right: 9, width: 10, height: 10, borderRadius: "50%", background: "var(--gold)", border: "2px solid var(--bg)" }} />}
    </button>
  );
}

export function AppShell({ route, children, bare, detail }: { route: string; children: ReactNode; bare?: boolean; detail?: boolean }) {
  const { go, s } = useApp();
  const root = route.split("/")[0];
  return (
    <div className="shell">
      <nav className="side" aria-label="Main">
        <div style={{ padding: "4px 10px 18px" }}><Wordmark size={20} /></div>
        <button className="btn gold block" onClick={() => go("chat")} style={{ marginBottom: 12 }}><CirclePlus size={18} />New case</button>
        {NAV.map(({ r, l, i: I }) => <button key={r} className="navbtn" aria-current={root === r ? "page" : undefined} onClick={() => go(r)}><I size={20} />{l}</button>)}
        <div className="grow" />
        <div className="stat sm"><div className="xs muted">Reports available</div><div className="h2" style={{ fontSize: "1.8rem" }}>{s.credits}</div></div>
      </nav>
      <div className="main">
        {!detail && !bare && (
          <div className="topbar" style={{ flexWrap: "wrap" }}>
            <span className="grow ttl"><span className="h3 serif" style={{ fontSize: "1.25rem" }}>{NAV.find((n) => n.r === root)?.l ?? ""}</span></span>
            <button className="chip gold" onClick={() => go("credits")} aria-label={`${s.credits} reports available`}><Wallet size={13} />{s.credits}</button>
            <Bell_ />
            <ProfileSwitcher />
          </div>
        )}
        {children}
        {!bare && (
          <nav className="tabbar" aria-label="Primary">
            {[["home", "Home", Home], ["cases", "Cases", FolderOpen]].map(([r, l, I]) => { const Ic = I as typeof Home; return <button key={r as string} className="tab" aria-current={root === r ? "page" : undefined} onClick={() => go(r as string)}><Ic size={22} />{l as string}</button>; })}
            <button className="fab" aria-label="New case" onClick={() => go("chat")}><CirclePlus size={28} /></button>
            {[["book", "Book", BookHeart], ["settings", "Account", Settings]].map(([r, l, I]) => { const Ic = I as typeof Home; return <button key={r as string} className="tab" aria-current={root === r ? "page" : undefined} onClick={() => go(r as string)}><Ic size={22} />{l as string}</button>; })}
          </nav>
        )}
      </div>
    </div>
  );
}
