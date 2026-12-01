"use client";
/* eslint-disable react/no-unescaped-entities */
import { Bell, ChevronRight, Download, FileCheck2, Globe, HelpCircle, LogOut, Moon, PlayCircle, ShieldCheck, Sun, Trash2, Users } from "lucide-react";
import { useState } from "react";
import { useApp } from "../_lib/store";
import { Avatar, Btn, Chip, Header, Modal, SimTag, Toggle, fmtDate, fmtTime } from "../_ui/kit";

const Row = ({ icon, label, sub, onClick, right }: { icon: React.ReactNode; label: string; sub?: string; onClick?: () => void; right?: React.ReactNode }) => (
  <button className="li" onClick={onClick} disabled={!onClick}><span className="teal">{icon}</span><div className="grow"><div style={{ fontWeight: 600 }}>{label}</div>{sub && <div className="xs muted">{sub}</div>}</div>{right ?? (onClick && <ChevronRight size={16} className="faint" />)}</button>
);

export function Settings() {
  const { s, set, go, signOut, active } = useApp();
  const [out, setOut] = useState(false);
  return (
    <div className="scroll"><div className="page col" style={{ gap: 14 }}>
      <button className="card click row" onClick={() => go("account")}><Avatar p={{ name: "Asha Verma", hue: 168 }} size="lg" /><div className="grow"><div className="h3">Asha Verma</div><div className="xs muted">asha.demo@example.com · Google account</div></div><ChevronRight className="faint" /></button>
      <div className="card flat">
        <Row icon={<Users size={20} />} label="Family profiles" sub={`${s.profiles.length} of 5 used`} onClick={() => go("family")} />
        <Row icon={<ShieldCheck size={20} />} label="Privacy & data" sub="Control, export or delete your information" onClick={() => go("privacy")} />
        <Row icon={<FileCheck2 size={20} />} label="Consent history" onClick={() => go("consent-history")} />
        <Row icon={<Bell size={20} />} label="Notifications" onClick={() => go("notif-prefs")} />
        <Row icon={<Globe size={20} />} label="Language" sub={s.lang} onClick={() => go("language")} />
      </div>
      <div className="card flat col"><div className="row"><span className="teal">{s.theme === "dark" ? <Moon size={20} /> : <Sun size={20} />}</span><div className="grow h3">Appearance</div></div>
        <div className="seg" role="group" aria-label="Theme">{(["dark", "light"] as const).map((t) => <button key={t} aria-pressed={s.theme === t} onClick={() => set({ theme: t })}>{t === "dark" ? "Dark" : "Light"}</button>)}</div></div>
      <div className="card flat">
        <Row icon={<PlayCircle size={20} />} label="Replay the welcome tutorial" onClick={() => go("tutorial-replay")} />
        <Row icon={<HelpCircle size={20} />} label="Help & support" onClick={() => go("help")} />
      </div>
      <Btn kind="ghost" onClick={() => setOut(true)}><LogOut size={16} />Sign out</Btn>
      <p className="xs faint center">Rohini AI 2.0 design preview · viewing {active?.name}</p>
      <Modal open={out} onClose={() => setOut(false)} title="Sign out?" actions={<><Btn kind="quiet" onClick={() => setOut(false)}>Stay signed in</Btn><Btn kind="gold" onClick={() => { setOut(false); signOut(); }}>Sign out</Btn></>}>
        <p className="muted">Your profiles and reports stay safely in your account. You'll sign back in with Google.</p>
      </Modal>
    </div></div>
  );
}

export function Account() {
  const { s } = useApp();
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Account" back="settings" />
      <div className="scroll"><div className="page col" style={{ gap: 12 }}>
        <div className="center col" style={{ alignItems: "center" }}><Avatar p={{ name: "Asha Verma", hue: 168 }} size="xl" /><h2 className="h2">Asha Verma</h2><div className="muted sm">asha.demo@example.com</div></div>
        <div className="card flat">{[["Sign-in method", "Google"], ["Profiles", `${s.profiles.length} of 5`], ["Reports available", String(s.credits)], ["Member since", "Nov 2026"]].map(([k, v]) => <div key={k} className="li"><span className="grow muted">{k}</span><b>{v}</b></div>)}</div>
        <p className="xs faint">Name and photo come from your Google account. There is no password to manage.</p>
      </div></div></div>
  );
}

export function Privacy() {
  const { go } = useApp();
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Privacy & data" back="settings" />
      <div className="scroll"><div className="page col" style={{ gap: 12 }}>
        <div className="callout teal sm"><ShieldCheck size={18} style={{ flex: "none" }} />Your records are kept per profile and are only visible to your account. We don't sell your information.</div>
        <div className="card flat">
          <Row icon={<Download size={20} />} label="Export my data" sub="Get a copy of everything" onClick={() => go("export")} />
          <Row icon={<FileCheck2 size={20} />} label="Consent history" sub="What you agreed to, and when" onClick={() => go("consent-history")} />
          <Row icon={<Trash2 size={20} />} label="Delete my account" sub="Permanently remove your data" onClick={() => go("delete")} />
        </div>
        <div className="callout warn sm">Preview status: Rohini remains in synthetic-data-only mode until the security, privacy and legal release gates are met. Please never enter real medical information.</div>
      </div></div></div>
  );
}

export function ConsentHistory() {
  const { s } = useApp();
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Consent history" back="settings" />
      <div className="scroll"><div className="page col" style={{ gap: 10 }}>
        {s.consent.length === 0 ? <p className="muted">No consent recorded yet.</p> : s.consent.map((c) => <div key={c.id} className="card flat col" style={{ gap: 4 }}><div className="h3">{c.scope}</div><div className="row wrap xs muted"><Chip tone="teal">Version {c.version}</Chip><Chip>Policy {c.policy}</Chip><span>{fmtDate(c.ts)} · {fmtTime(c.ts)}</span></div></div>)}
        <p className="xs faint">You'll be asked again only if the policy changes in a material way, or before a new kind of data sharing you choose.</p>
      </div></div></div>
  );
}

export function ExportData() {
  const { s, toast, back } = useApp();
  const [sel, setSel] = useState<Record<string, boolean>>(() => Object.fromEntries(s.profiles.map((p) => [p.id, true])));
  const [done, setDone] = useState(false);
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Export my data" back="privacy" right={<SimTag>Simulated</SimTag>} />
      <div className="scroll"><div className="page col" style={{ gap: 12, maxWidth: 560 }}>
        <p className="muted">Choose whose records to include. We'll prepare a copy and notify you when it's ready to download.</p>
        <div className="card flat">{s.profiles.map((p) => <button key={p.id} className="li" role="checkbox" aria-checked={!!sel[p.id]} onClick={() => setSel({ ...sel, [p.id]: !sel[p.id] })}><span className="check" aria-checked={!!sel[p.id]}>{sel[p.id] ? "✓" : ""}</span><Avatar p={p} size="sm" /><span className="grow">{p.name}</span></button>)}</div>
        {done ? <div className="callout teal">Request received. We'll notify you when your export is ready (usually within 24 hours).</div> : <Btn kind="gold" disabled={!Object.values(sel).some(Boolean)} onClick={() => { setDone(true); toast("Export requested (simulated)"); }}>Request export</Btn>}
        <Btn kind="quiet" onClick={back}>Back</Btn>
      </div></div></div>
  );
}

export function DeleteAccount() {
  const { signOut, reset, toast } = useApp();
  const [t, setT] = useState(""); const [open, setOpen] = useState(false);
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Delete my account" back="privacy" />
      <div className="scroll"><div className="page col" style={{ gap: 14, maxWidth: 560 }}>
        <div className="callout danger">Deleting your account permanently removes all family profiles, reports, documents and conversations. This cannot be undone.</div>
        <ul className="muted sm" style={{ paddingLeft: 18, margin: 0 }}><li>Export anything you want to keep first.</li><li>Unused report credits cannot be refunded.</li><li>In production there is a short grace period so a mistake can be undone.</li></ul>
        <div className="field"><label htmlFor="dt">Type <b>DELETE</b> to continue</label><input id="dt" className="input" value={t} onChange={(e) => setT(e.target.value)} autoComplete="off" /></div>
        <Btn kind="danger" disabled={t !== "DELETE"} onClick={() => setOpen(true)}><Trash2 size={16} />Delete my account</Btn>
        <Modal open={open} onClose={() => setOpen(false)} title="Last check" actions={<><Btn kind="gold" onClick={() => setOpen(false)}>Keep my account</Btn><Btn kind="danger" onClick={() => { setOpen(false); reset(); toast("Demo data cleared (nothing real was deleted)"); void signOut; }}>Yes, delete</Btn></>}><p className="muted">This is a simulation. Confirming resets the demo data on this device.</p></Modal>
      </div></div></div>
  );
}

export function NotifPrefs() {
  const { s, set } = useApp();
  const P = s.prefs;
  const items: [keyof typeof P, string, string][] = [["reportReady", "Report ready", "When your analysis is complete"], ["push", "Push notifications", "On this device"], ["email", "Email", "Summaries and receipts"], ["reminders", "Appointment reminders", "Day-before and morning-of"]];
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Notifications" back="settings" />
      <div className="scroll"><div className="page card flat">{items.map(([k, l, d]) => <div key={k} className="li"><div className="grow"><div style={{ fontWeight: 600 }}>{l}</div><div className="xs muted">{d}</div></div><Toggle on={P[k]} label={l} onChange={(v) => set({ prefs: { ...P, [k]: v } })} /></div>)}</div></div></div>
  );
}

export function Language() {
  const { s, set, toast } = useApp();
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Language" back="settings" />
      <div className="scroll"><div className="page col" style={{ gap: 10 }}>
        <div className="card flat">{(["English", "हिन्दी"] as const).map((l) => <button key={l} className="li" onClick={() => { set({ lang: l }); toast(l === "English" ? "Language set to English" : "भाषा हिन्दी चुनी गई (केवल पूर्वावलोकन)"); }}><span className="grow" lang={l === "English" ? "en" : "hi"} style={{ fontWeight: 600 }}>{l}</span>{s.lang === l && <Chip tone="teal">Selected</Chip>}</button>)}</div>
        <div className="callout dashed xs">Preview: the interface text does not translate here. Production will translate all patient-facing text and reports.</div>
      </div></div></div>
  );
}

export function Help() {
  const items = [["How many questions can I ask?", "Twenty per completed report. A new analysis gets its own twenty."], ["Does a follow-up question use a report?", "No. Only a new analysis uses a report."], ["Is Rohini a doctor?", "No. It helps you understand your records and prepare for a conversation with a qualified doctor."], ["What if it's an emergency?", "Call 112 or 108 right away. Do not wait for a report."]];
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Help & support" back="settings" />
      <div className="scroll"><div className="page col" style={{ gap: 10 }}>{items.map(([q, a]) => <details key={q} className="card flat"><summary style={{ cursor: "pointer", fontWeight: 600 }}>{q}</summary><p className="muted sm" style={{ marginTop: 8 }}>{a}</p></details>)}
        <div className="card col"><h3 className="h3">Contact support</h3><p className="muted sm">Email and chat support are not connected in this preview.</p><Btn kind="ghost" disabled>Write to support</Btn></div></div></div></div>
  );
}
