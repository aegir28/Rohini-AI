"use client";
/* eslint-disable react/no-unescaped-entities */
// PROTOTYPE-ONLY testing panel. This file is part of /design-preview and is never imported by the patient app.
import { motion } from "framer-motion";
import { RotateCcw, X } from "lucide-react";
import { MAX_PROFILES, SAMPLE_FILES, SAMPLE_PROFILES } from "../_lib/data";
import { uid, useApp } from "../_lib/store";
import type { SimMode } from "../_lib/types";
import { Btn } from "./kit";

const CASE = "c-asha-1";

export function useInventory() {
  const { s, set, go, jump, sendCase, reset } = useApp();
  const demo = (mode: SimMode) => {
    set((c) => ({ sim: mode, credits: Math.max(1, c.credits), activeId: c.activeId ?? c.profiles[0]?.id ?? null }));
    jump("home");
    setTimeout(() => {
      const r = sendCase(mode === "partial" ? "Mother's thyroid results and a photo that is hard to read." : "Chest tightness on stairs for six weeks; sharing my latest blood tests and ECG photo.", SAMPLE_FILES.slice(0, 3).map((f) => ({ id: uid("f"), ...f, state: "done" as const, progress: 100 })));
      if (r.caseId) go(`analysis/${r.caseId}`);
    }, 80);
  };
  const count = (n: number) => { set((c) => ({ fu: { ...c.fu, [CASE]: { ...(c.fu[CASE] ?? { msgs: [] }), asked: n, msgs: n === 0 ? [] : (c.fu[CASE]?.msgs ?? []) } } })); jump(`ask/${CASE}`); };
  const fill = (n: number) => { set((c) => { const have = new Set(c.profiles.map((p) => p.id)); const add = SAMPLE_PROFILES.filter((p) => !have.has(p.id)).slice(0, Math.max(0, n - c.profiles.length)); return { profiles: [...c.profiles, ...add] }; }); jump("profiles"); };
  const files = () => { set(() => ({ draft: { text: "For about six weeks I get a tight feeling in my chest when I climb stairs. It settles with rest.", files: SAMPLE_FILES.slice(0, 3).map((f) => ({ id: uid("f"), ...f, state: "done" as const, progress: 100 })) } })); jump("chat"); };
  const rohan = s.profiles.find((p) => p.id === "p-rohan");
  const R = (p: string) => () => jump(p);
  const INV: { n: number; g: string; l: string; run: () => void }[] = [
    { n: 1, g: "A · Public & sign-in", l: "Splash", run: R("splash") }, { n: 2, g: "A · Public & sign-in", l: "Welcome", run: R("welcome") },
    { n: 3, g: "A · Public & sign-in", l: "Google sign-up (account chooser)", run: R("google") }, { n: 4, g: "A · Public & sign-in", l: "Google sign-in", run: R("signin") },
    { n: 5, g: "A · Public & sign-in", l: "One-time consent", run: R("consent") }, { n: 6, g: "A · Public & sign-in", l: "Tutorial (4 screens)", run: R("tutorial") },
    { n: 7, g: "B · Family", l: "Profile selection", run: R("profiles") }, { n: 8, g: "B · Family", l: "Add family member", run: R("profile-add") },
    { n: 9, g: "B · Family", l: "Edit family member (and delete)", run: () => { if (!rohan) fill(2); setTimeout(() => go("profile-edit/p-rohan"), 120); } },
    { n: 11, g: "B · Family", l: "Switch profile (home + selector)", run: R("home") }, { n: 12, g: "B · Family", l: "Maximum five profiles", run: () => fill(MAX_PROFILES) },
    { n: 13, g: "C · Main", l: "Home dashboard", run: R("home") }, { n: 14, g: "C · Main", l: "Recent cases", run: R("cases") },
    { n: 15, g: "C · Main", l: "Medical history overview", run: R("history") },
    { n: 16, g: "C · Main", l: "Profile-specific home (Rohan)", run: () => { if (!rohan) fill(2); set({ activeId: "p-rohan" }); jump("home"); } },
    { n: 17, g: "C · Main", l: "Notifications", run: R("notifications") },
    { n: 18, g: "D · New case", l: "New case chat (empty)", run: () => { set({ draft: { text: "", files: [] } }); jump("chat"); } },
    { n: 21, g: "D · New case", l: "Chat with 3 attachments", run: files },
    { n: 26, g: "E · Analysis", l: "Normal processing", run: () => demo("normal") }, { n: 28, g: "E · Analysis", l: "Slow processing (background)", run: () => demo("slow") },
    { n: 29, g: "E · Analysis", l: "Network interruption / reconnect", run: () => demo("network") }, { n: 30, g: "E · Analysis", l: "Partial failure", run: () => demo("partial") },
    { n: 32, g: "E · Analysis", l: "Failed → retry", run: () => demo("fail") }, { n: 31, g: "E · Analysis", l: "Completed state", run: R(`analysis/${CASE}`) },
    { n: 33, g: "F · Report", l: "Patient-friendly report", run: R(`report/${CASE}`) }, { n: 34, g: "F · Report", l: "Important findings", run: R(`report/${CASE}?tab=findings`) },
    { n: 35, g: "F · Report", l: "Timeline", run: R(`report/${CASE}?tab=timeline`) }, { n: 36, g: "F · Report", l: "Results & medicines", run: R(`report/${CASE}?tab=labs`) },
    { n: 37, g: "F · Report", l: "Evidence & sources", run: R(`report/${CASE}?tab=evidence`) }, { n: 39, g: "F · Report", l: "Uncertainty, contradictions, missing", run: R(`report/${CASE}?tab=gaps`) },
    { n: 41, g: "F · Report", l: "Questions & doctor brief", run: R(`report/${CASE}?tab=doctor`) }, { n: 43, g: "F · Report", l: "PDF preview", run: R(`pdf/${CASE}`) }, { n: 45, g: "F · Report", l: "Report history", run: R("history-reports") },
    { n: 46, g: "G · Follow-up", l: "Ask Rohini — fresh (20 left)", run: () => count(0) }, { n: 51, g: "G · Follow-up", l: "19 left", run: () => count(1) },
    { n: 52, g: "G · Follow-up", l: "5 left", run: () => count(15) }, { n: 53, g: "G · Follow-up", l: "1 left", run: () => count(19) }, { n: 54, g: "G · Follow-up", l: "0 left", run: () => count(20) },
    { n: 55, g: "G · Follow-up", l: "Seeded history (17 left)", run: R("ask/c-asha-2") },
    { n: 56, g: "H · Other", l: "Health Book", run: R("book") }, { n: 57, g: "H · Other", l: "Medication history", run: R("meds") }, { n: 58, g: "H · Other", l: "Appointments", run: R("appts") },
    { n: 59, g: "H · Other", l: "Nearby care", run: R("nearby") }, { n: 60, g: "H · Other", l: "Second-opinion preparation", run: R("second") },
    { n: 61, g: "I · Credits", l: "Balance & packages", run: R("credits") }, { n: 63, g: "I · Credits", l: "Purchase preview", run: () => jump(`credits?buy=family&t=${Date.now()}`) },
    { n: 64, g: "I · Credits", l: "Purchase success", run: () => { set({ buyOutcome: "success" }); jump(`credits?buy=single&go=1&t=${Date.now()}`); } },
    { n: 65, g: "I · Credits", l: "Purchase pending", run: () => { set({ buyOutcome: "pending" }); jump(`credits?buy=single&go=1&t=${Date.now()}`); } },
    { n: 66, g: "I · Credits", l: "Purchase failure", run: () => { set({ buyOutcome: "failure" }); jump(`credits?buy=single&go=1&t=${Date.now()}`); } },
    { n: 67, g: "I · Credits", l: "Restore / reconcile", run: R("restore") }, { n: 68, g: "I · Credits", l: "Transaction history", run: R("txns") },
    { n: 69, g: "J · Account", l: "Settings hub", run: R("settings") }, { n: 70, g: "J · Account", l: "Account", run: R("account") }, { n: 71, g: "J · Account", l: "Family management", run: R("family") },
    { n: 72, g: "J · Account", l: "Privacy", run: R("privacy") }, { n: 73, g: "J · Account", l: "Consent history", run: R("consent-history") }, { n: 74, g: "J · Account", l: "Data export", run: R("export") },
    { n: 75, g: "J · Account", l: "Account deletion", run: R("delete") }, { n: 76, g: "J · Account", l: "Notification preferences", run: R("notif-prefs") },
    { n: 77, g: "J · Account", l: "Language", run: R("language") }, { n: 78, g: "J · Account", l: "Replay tutorial", run: R("tutorial-replay") }, { n: 79, g: "J · Account", l: "Help & support", run: R("help") },
    { n: 80, g: "K · Internal concept", l: "Operator console (never in patient nav)", run: R("ops") },
  ];
  return { INV, demo, reset, fill, count };
}

export function DevPanel({ onClose }: { onClose: () => void }) {
  const { s, set, reset, go, jump, toast } = useApp();
  const { INV, fill } = useInventory();
  const groups = Array.from(new Set(INV.map((x) => x.g)));
  return (
    <motion.aside className="pnav" initial={{ x: 40, opacity: 0 }} animate={{ x: 0, opacity: 1 }} exit={{ x: 40, opacity: 0 }} aria-label="Preview tools">
      <div className="row" style={{ padding: "12px 16px", borderBottom: "1px solid var(--line)" }}>
        <div className="grow"><div className="eyebrow">Prototype only</div><div className="h3">Preview tools</div></div>
        <button className="ib" aria-label="Close tools" onClick={onClose}><X /></button>
      </div>
      <div className="body">
        <div className="callout dashed xs">This panel and everything in it exists only in <code>/design-preview</code>. It never ships in the patient app.</div>
        <h4>Quick controls</h4>
        <div className="row wrap">
          <Btn small kind="ghost" onClick={() => { reset(); toast("Demo data reset"); onClose(); }}><RotateCcw size={14} />Reset all demo data</Btn>
          <Btn small kind="ghost" onClick={() => { reset(); onClose(); go("welcome"); }}>Start onboarding from the beginning</Btn>
        </div>
        <div className="row" style={{ marginTop: 10 }}><span className="sm grow">Theme</span><div className="seg">{(["dark", "light"] as const).map((t) => <button key={t} aria-pressed={s.theme === t} onClick={() => set({ theme: t })}>{t}</button>)}</div></div>
        <div className="row" style={{ marginTop: 10 }}><span className="sm grow">Analysis behaviour</span>
          <select className="input" style={{ width: "auto", minHeight: 36, padding: "2px 8px" }} aria-label="Analysis behaviour" value={s.sim} onChange={(e) => set({ sim: e.target.value as SimMode })}>{(["normal", "slow", "network", "partial", "fail"] as SimMode[]).map((m) => <option key={m}>{m}</option>)}</select></div>
        <div className="row" style={{ marginTop: 10 }}><span className="sm grow">Reports available</span><div className="seg">{[0, 1, 3].map((n) => <button key={n} aria-pressed={s.credits === n} onClick={() => set({ credits: n })}>{n}</button>)}</div></div>
        <h4>Select a sample profile</h4>
        <div className="row wrap">{s.profiles.map((p) => <button key={p.id} className="chip" style={s.activeId === p.id ? { borderColor: "var(--gold)" } : undefined} onClick={() => { set({ activeId: p.id, profileChosen: true }); jump("home"); onClose(); }}>{p.name.split(" ")[0]}</button>)}</div>
        <div className="row wrap" style={{ marginTop: 8 }}>{[2, 4, 5].map((n) => <button key={n} className="chip" onClick={() => { fill(n); onClose(); }}>Fill to {n} profiles</button>)}</div>
        <h4>Question count (latest report)</h4>
        <div className="row wrap">{[0, 1, 15, 19, 20].map((n) => <button key={n} className="chip" onClick={() => { INV.find((x) => x.l.startsWith(n === 0 ? "Ask Rohini — fresh" : n === 1 ? "19 left" : n === 15 ? "5 left" : n === 19 ? "1 left" : "0 left"))?.run(); onClose(); }}>{n} asked</button>)}</div>
        {groups.map((g) => (
          <div key={g}><h4>{g}</h4>{INV.filter((x) => x.g === g).map((x) => <button key={x.n} className="lk" onClick={() => { x.run(); onClose(); }}><b>{x.n}</b>{x.l}</button>)}</div>
        ))}
      </div>
    </motion.aside>
  );
}
