"use client";

import { Bell, ChevronRight, Download, FileCheck2, FlaskConical, Globe, HelpCircle, LogOut, Moon, PlayCircle, ShieldCheck, Sun, Trash2, Users } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { SUPPORT_CONTACT } from "@/config/support";
import { applyTheme, readTheme, saveTheme, type Theme } from "@/features/settings/theme";
import { useAuth } from "../auth/auth";
import { patientApi } from "../lib/api";
import { MAX_PROFILES, QUESTION_LIMIT, SYNTHETIC_NOTICE } from "../lib/constants";
import { local } from "../lib/storage";
import { hueFor } from "../lib/hue";
import { useAccount } from "../state/account";
import { Avatar, Btn, Chip, Header, Modal, Toggle, fmtDate, fmtTime, useToast } from "../ui/kit";

const Row = ({ icon, label, sub, onClick, right }: { icon: ReactNode; label: string; sub?: string; onClick?: () => void; right?: ReactNode }) => (
  <button type="button" className="li" onClick={onClick} disabled={!onClick}>
    <span className="teal">{icon}</span>
    <div className="grow"><div style={{ fontWeight: 600 }}>{label}</div>{sub && <div className="xs muted">{sub}</div>}</div>
    {right ?? (onClick && <ChevronRight size={16} className="faint" />)}
  </button>
);

const PREFS_KEY = "advisorai.prefs.v2";
type Prefs = { reportReady: boolean; push: boolean; email: boolean; lang: "English" | "हिन्दी" };
const DEFAULT_PREFS: Prefs = { reportReady: true, push: true, email: false, lang: "English" };
function readPrefs(): Prefs {
  try { return { ...DEFAULT_PREFS, ...(JSON.parse(local.get(PREFS_KEY) ?? "{}") as Partial<Prefs>) }; } catch { return DEFAULT_PREFS; }
}
function usePrefs(): [Prefs, (p: Partial<Prefs>) => void] {
  const [p, setP] = useState<Prefs>(DEFAULT_PREFS);
  useEffect(() => setP(readPrefs()), []);
  return [p, (patch) => setP((cur) => { const n = { ...cur, ...patch }; local.set(PREFS_KEY, JSON.stringify(n)); return n; })];
}

export function Settings() {
  const { user, signOut } = useAuth();
  const { profiles } = useAccount();
  const router = useRouter();
  const [prefs] = usePrefs();
  const [theme, setTheme] = useState<Theme>("dark");
  const [out, setOut] = useState(false);
  useEffect(() => setTheme(readTheme(user?.email)), [user?.email]);
  const pick = (t: Theme) => { setTheme(t); saveTheme(user?.email, t); applyTheme(t); };
  const name = user?.name || user?.email || "Your account";
  return (
    <div className="scroll"><div className="page col" style={{ gap: 14 }}>
      <button type="button" className="card click row" onClick={() => router.push("/settings/account")}>
        <Avatar p={{ name, hue: hueFor(user?.email ?? "x") }} size="lg" />
        <div className="grow"><div className="h3">{name}</div><div className="xs muted">{user?.email} · Google account</div></div><ChevronRight className="faint" />
      </button>
      <div className="card flat">
        <Row icon={<Users size={20} />} label="Family profiles" sub={`${profiles.length} of ${MAX_PROFILES} used`} onClick={() => router.push("/settings/family")} />
        <Row icon={<ShieldCheck size={20} />} label="Privacy & data" sub="Control, export or delete your information" onClick={() => router.push("/settings/privacy")} />
        <Row icon={<FileCheck2 size={20} />} label="Consent history" onClick={() => router.push("/settings/consent")} />
        <Row icon={<Bell size={20} />} label="Notifications" onClick={() => router.push("/settings/notifications")} />
        <Row icon={<Globe size={20} />} label="Language" sub={prefs.lang} onClick={() => router.push("/settings/language")} />
      </div>
      <div className="card flat col"><div className="row"><span className="teal">{theme === "light" ? <Sun size={20} /> : <Moon size={20} />}</span><div className="grow h3">Appearance</div></div>
        <div className="seg" role="group" aria-label="Theme">{(["dark", "light", "system"] as const).map((t) => <button type="button" key={t} aria-pressed={theme === t} onClick={() => pick(t)}>{t === "dark" ? "Dark" : t === "light" ? "Light" : "System"}</button>)}</div></div>
      <div className="card flat">
        <Row icon={<PlayCircle size={20} />} label="Replay the welcome tutorial" onClick={() => router.push("/settings/tutorial")} />
        <Row icon={<HelpCircle size={20} />} label="Help & support" onClick={() => router.push("/settings/help")} />
      </div>
      <Btn kind="ghost" onClick={() => setOut(true)}><LogOut size={16} />Sign out</Btn>
      <Modal open={out} onClose={() => setOut(false)} title="Sign out?" actions={<><Btn kind="quiet" onClick={() => setOut(false)}>Stay signed in</Btn><Btn kind="gold" onClick={() => { setOut(false); signOut(); router.replace("/welcome"); }}>Sign out</Btn></>}>
        <p className="muted">Your profiles and reports stay safely in your account. You&apos;ll sign back in with Google.</p>
      </Modal>
    </div></div>
  );
}

export function Account() {
  const { user } = useAuth();
  const { profiles, credits } = useAccount();
  const name = user?.name || user?.email || "Your account";
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Account" back="/settings" />
      <div className="scroll"><div className="page col" style={{ gap: 12 }}>
        <div className="center col" style={{ alignItems: "center" }}><Avatar p={{ name, hue: hueFor(user?.email ?? "x") }} size="xl" /><h2 className="h2">{name}</h2><div className="muted sm">{user?.email}</div></div>
        <div className="card flat">{[["Sign-in method", "Google"], ["Profiles", `${profiles.length} of ${MAX_PROFILES}`], ["Reports available", String(credits?.balance ?? "·")]].map(([k, v]) => <div key={k} className="li"><span className="grow muted">{k}</span><b>{v}</b></div>)}</div>
        <p className="xs faint">Name and photo come from your Google account. There is no password to manage.</p>
      </div></div></div>
  );
}

export function Privacy() {
  const router = useRouter();
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Privacy & data" back="/settings" />
      <div className="scroll"><div className="page col" style={{ gap: 12 }}>
        <div className="callout teal sm"><ShieldCheck size={18} style={{ flex: "none" }} />Your records are kept per profile and are only visible to your account. We don&apos;t sell your information.</div>
        <div className="card flat">
          <Row icon={<Download size={20} />} label="Export my data" sub="Get a copy of everything" onClick={() => router.push("/settings/export")} />
          <Row icon={<FileCheck2 size={20} />} label="Consent history" sub="What you agreed to, and when" onClick={() => router.push("/settings/consent")} />
          <Row icon={<Trash2 size={20} />} label="Delete my account" sub="Permanently remove your data" onClick={() => router.push("/settings/delete")} />
        </div>
        <div className="callout warn sm"><FlaskConical size={18} style={{ flex: "none" }} />{SYNTHETIC_NOTICE}</div>
      </div></div></div>
  );
}

export function ConsentHistory() {
  const { consent } = useAccount();
  const rows = consent?.history ?? [];
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Consent history" back="/settings" />
      <div className="scroll"><div className="page col" style={{ gap: 10 }}>
        {rows.length === 0 ? <p className="muted">No consent recorded yet.</p> : rows.map((c) => <div key={c.id} className="card flat col" style={{ gap: 4 }}><div className="h3">{c.scope}</div><div className="row wrap xs muted"><Chip tone="teal">Version {c.version}</Chip><Chip>Policy {c.policyVersion}</Chip><span>{fmtDate(c.acceptedAt)} · {fmtTime(c.acceptedAt)}</span></div></div>)}
        <p className="xs faint">You&apos;ll be asked again only if the policy changes in a material way, or before a new kind of data sharing you choose.</p>
      </div></div></div>
  );
}

export function ExportData() {
  const toast = useToast();
  const [state, setState] = useState<"idle" | "busy" | "done" | "error">("idle");
  const [result, setResult] = useState<{ profiles: number; reports: number; data: unknown } | null>(null);
  const run = async () => {
    setState("busy");
    try { const r = await patientApi.exportMyData(); setResult(r); setState("done"); toast("Your data is ready"); } catch { setState("error"); }
  };
  const download = () => {
    if (!result) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(result.data, null, 2)], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url; a.download = "my-rohini-data.json"; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Export my data" back="/settings/privacy" />
      <div className="scroll"><div className="page col" style={{ gap: 12, maxWidth: 560 }}>
        <p className="muted">We&apos;ll prepare a copy of everything held about your account and all its profiles, as one readable file.</p>
        {state === "done" && result ? <div className="callout teal" role="status">Ready: {result.profiles} profile{result.profiles === 1 ? "" : "s"} and {result.reports} report{result.reports === 1 ? "" : "s"}. <Btn kind="gold" small onClick={download}><Download size={15} />Download</Btn></div> : <Btn kind="gold" disabled={state === "busy"} onClick={run}>{state === "busy" ? "Preparing…" : "Request export"}</Btn>}
        {state === "error" && <p role="alert" className="xs" style={{ color: "var(--danger)" }}>We couldn&apos;t prepare your export. Please try again.</p>}
      </div></div></div>
  );
}

export function DeleteAccount() {
  const { signOut } = useAuth();
  const router = useRouter();
  const [t, setT] = useState("");
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const go = async () => {
    setBusy(true); setErr("");
    try { await patientApi.deleteMyAccount(); signOut(); router.replace("/welcome"); } catch { setErr("We couldn't delete your account. Please try again."); setBusy(false); }
  };
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Delete my account" back="/settings/privacy" />
      <div className="scroll"><div className="page col" style={{ gap: 14, maxWidth: 560 }}>
        <div className="callout danger">Deleting your account permanently removes all family profiles, reports, documents and conversations. This cannot be undone.</div>
        <ul className="muted sm" style={{ paddingLeft: 18, margin: 0 }}><li>Export anything you want to keep first.</li><li>Unused report credits cannot be refunded.</li></ul>
        <div className="field"><label htmlFor="dt">Type <b>DELETE</b> to continue</label><input id="dt" className="input" value={t} onChange={(e) => setT(e.target.value)} autoComplete="off" /></div>
        <Btn kind="danger" disabled={t !== "DELETE"} onClick={() => setOpen(true)}><Trash2 size={16} />Delete my account</Btn>
        <Modal open={open} onClose={() => setOpen(false)} title="Last check" actions={<><Btn kind="gold" onClick={() => setOpen(false)}>Keep my account</Btn><Btn kind="danger" disabled={busy} onClick={go}>Yes, delete</Btn></>}>
          <p className="muted">Everything in this account will be removed for good.</p>{err && <p role="alert" className="xs" style={{ color: "var(--danger)" }}>{err}</p>}
        </Modal>
      </div></div></div>
  );
}

export function NotifPrefs() {
  const [p, set] = usePrefs();
  const items: [keyof Omit<Prefs, "lang">, string, string][] = [["reportReady", "Report ready", "When your analysis is complete"], ["push", "Push notifications", "On this device"], ["email", "Email", "Summaries and receipts"]];
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Notifications" back="/settings" />
      <div className="scroll"><div className="page card flat">{items.map(([k, l, d]) => <div key={k} className="li"><div className="grow"><div style={{ fontWeight: 600 }}>{l}</div><div className="xs muted">{d}</div></div><Toggle on={p[k]} label={l} onChange={(v) => set({ [k]: v })} /></div>)}</div></div></div>
  );
}

export function Language() {
  const [p, set] = usePrefs();
  const toast = useToast();
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Language" back="/settings" />
      <div className="scroll"><div className="page col" style={{ gap: 10 }}>
        <div className="card flat">{(["English", "हिन्दी"] as const).map((l) => <button type="button" key={l} className="li" onClick={() => { set({ lang: l }); toast(l === "English" ? "Language set to English" : "भाषा हिन्दी चुनी गई"); }}><span className="grow" lang={l === "English" ? "en" : "hi"} style={{ fontWeight: 600 }}>{l}</span>{p.lang === l && <Chip tone="teal">Selected</Chip>}</button>)}</div>
        <div className="callout dashed xs">Your choice is saved. Translated screens and reports are coming; for now text appears in English.</div>
      </div></div></div>
  );
}

export function Help() {
  const items = [["How many questions can I ask?", `${QUESTION_LIMIT} per completed report. A new analysis gets its own ${QUESTION_LIMIT}.`], ["Does a follow-up question use a report?", "No. Only a new analysis uses a report."], ["Is Rohini a doctor?", "No. It helps you understand your records and prepare for a conversation with a qualified doctor."], ["What if it's an emergency?", "Call 112 or 108 right away. Do not wait for a report."]];
  return (
    <div className="grow col" style={{ minHeight: 0 }}><Header title="Help & support" back="/settings" />
      <div className="scroll"><div className="page col" style={{ gap: 10 }}>{items.map(([q, a]) => <details key={q} className="card flat"><summary style={{ cursor: "pointer", fontWeight: 600, minHeight: 44 }}>{q}</summary><p className="muted sm" style={{ marginTop: 8 }}>{a}</p></details>)}
        <div className="card col"><h3 className="h3">Contact support</h3>{SUPPORT_CONTACT ? <p className="muted sm">{SUPPORT_CONTACT.href ? <a className="teal" href={SUPPORT_CONTACT.href}>{SUPPORT_CONTACT.text}</a> : SUPPORT_CONTACT.text}</p> : <p className="muted sm">Support contact details will appear here once they are set up.</p>}</div></div></div></div>
  );
}
