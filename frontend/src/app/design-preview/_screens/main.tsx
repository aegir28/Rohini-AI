"use client";
/* eslint-disable react/no-unescaped-entities */
import { motion } from "framer-motion";
import { AlertTriangle, ArrowRight, Bell, CheckCheck, ChevronRight, FileText, FolderOpen, Loader2, MessageSquarePlus, Paperclip, Sparkles } from "lucide-react";
import { useApp } from "../_lib/store";
import type { Case } from "../_lib/types";
import { QUESTION_LIMIT } from "../_lib/data";
import { Btn, Chip, Empty, Header, Spark, fmtDate, fmtTime } from "../_ui/kit";

const greet = () => { const h = new Date().getHours(); return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening"; };

export function CaseRow({ c }: { c: Case }) {
  const { go, s } = useApp();
  const left = QUESTION_LIMIT - (s.fu[c.id]?.asked ?? 0);
  const open = () => go(c.status === "ready" ? `report/${c.id}` : `analysis/${c.id}`);
  return (
    <motion.button layout initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="card click flat row" onClick={open}>
      <div style={{ width: 44, height: 44, borderRadius: 14, display: "grid", placeItems: "center", background: c.status === "failed" ? "var(--danger-soft)" : "var(--teal-soft)", flex: "none" }}>
        {c.status === "processing" ? <Loader2 className="spin teal" size={20} /> : c.status === "failed" ? <AlertTriangle size={20} style={{ color: "var(--danger)" }} /> : <FileText className="teal" size={20} />}
      </div>
      <div className="grow">
        <div className="h3" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{c.title}</div>
        <div className="xs muted row wrap" style={{ gap: 8 }}>{fmtDate(c.createdAt)} · <Paperclip size={11} />{c.files.length}
          {c.status === "processing" && <Chip tone="gold">In progress</Chip>}{c.status === "failed" && <Chip tone="danger">Needs retry</Chip>}{c.status === "ready" && <Chip>{left} of {QUESTION_LIMIT} questions left</Chip>}</div>
      </div>
      <ChevronRight className="faint" size={18} />
    </motion.button>
  );
}

export function HomeScreen() {
  const { s, active, profileCases, go } = useApp();
  if (!active) return null;
  const first = active.name.split(" ")[0];
  const latest = profileCases.find((c) => c.status === "ready" && c.report);
  const lab = latest?.report?.labs[0];
  return (
    <div className="scroll"><div className="page wide col" style={{ gap: 20 }}>
      <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
        <div className="eyebrow">{active.owner ? "Your health story" : `Viewing ${first}'s records`}</div>
        <h1 className="h1" style={{ marginTop: 4 }}>{active.owner ? `${greet()}, ${first}.` : `${first}'s health story.`}</h1>
        {!active.owner && <p className="muted sm" style={{ marginTop: 6 }}>Everything below belongs to {first} only. Switch profiles from the top bar.</p>}
      </motion.div>

      <button className="card click row" onClick={() => go("chat")} style={{ padding: 20, background: "linear-gradient(135deg, var(--surface), var(--teal-soft))", gap: 16 }}>
        <div className="send" style={{ width: 52, height: 52 }}><MessageSquarePlus size={24} /></div>
        <div className="grow"><div className="h2">Tell Rohini what's happening</div><div className="muted sm">Describe it in your own words and attach your reports. No forms.</div></div>
        <ArrowRight className="gold" />
      </button>

      {s.credits < 1 && <div className="callout warn"><AlertTriangle size={18} style={{ flex: "none" }} /><span>You've used all your reports. <button className="gold" style={{ fontWeight: 600, textDecoration: "underline" }} onClick={() => go("credits")}>Get more</button> to start a new analysis. Existing reports stay free to open.</span></div>}

      <section className="col">
        <div className="row"><h2 className="h2 grow">Recent cases</h2><Btn kind="quiet" small onClick={() => go("cases")}>See all</Btn></div>
        {profileCases.length === 0 ? (
          <Empty icon={<Sparkles size={30} />} title={`No cases for ${first} yet`} body="Start with a few sentences about what's going on. You can add reports and photos as you go." action={<Btn kind="gold" onClick={() => go("chat")}>Start a case</Btn>} />
        ) : profileCases.slice(0, 3).map((c) => <CaseRow key={c.id} c={c} />)}
      </section>

      <div className="grid2">
        <section className="card col">
          <div className="row"><h3 className="h3 grow">Medical history at a glance</h3><Btn kind="quiet" small onClick={() => go("history")}>Open</Btn></div>
          {lab ? (<><div className="xs muted">{lab.name} · latest {lab.value} {lab.unit} (target {lab.ref})</div><Spark values={lab.history} dates={lab.dates} flag={lab.flag} /></>) : <p className="muted sm">Your timeline builds itself as you add records.</p>}
        </section>
        <section className="card col">
          <h3 className="h3">Helpful next steps</h3>
          {[["Add a clearer ECG copy", "chat"], ["Review your medication list", "meds"], ["Prepare for a second opinion", "second"]].map(([t, r]) => (
            <button key={t} className="li" style={{ padding: "10px 0" }} onClick={() => go(r)}><span className="grow">{t}</span><ChevronRight size={16} className="faint" /></button>
          ))}
        </section>
      </div>
    </div></div>
  );
}

export function CasesScreen() {
  const { profileCases, active, go } = useApp();
  return (
    <div className="scroll"><div className="page col">
      <p className="muted sm">Cases for <b>{active?.name}</b></p>
      {profileCases.length === 0 ? <Empty icon={<FolderOpen size={30} />} title="No cases yet" body="Your reports will appear here." action={<Btn kind="gold" onClick={() => go("chat")}>Start a case</Btn>} /> : profileCases.map((c) => <CaseRow key={c.id} c={c} />)}
      <Btn kind="ghost" onClick={() => go("history-reports")}>Report history</Btn>
    </div></div>
  );
}

export function ReportHistory() {
  const { profileCases, go, active } = useApp();
  const done = profileCases.filter((c) => c.status === "ready");
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title="Report history" sub={active?.name} back="cases" />
      <div className="scroll"><div className="page col">
        {done.length === 0 ? <Empty icon={<FileText size={28} />} title="No reports yet" body="Completed reports are kept here, each as a saved version." /> :
          done.map((c) => (<button key={c.id} className="card flat click row" onClick={() => go(`report/${c.id}`)}><div className="grow"><div className="h3">{c.title}</div><div className="xs muted">Version 1 · {fmtDate(c.report?.generatedAt ?? c.createdAt)}</div></div><ChevronRight className="faint" /></button>))}
        <p className="xs faint">Each report is saved as a snapshot, so it never changes after you read it.</p>
      </div></div>
    </div>
  );
}

export function HistoryOverview() {
  const { profileCases, active } = useApp();
  const rep = profileCases.find((c) => c.report)?.report;
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title="Medical history overview" sub={active?.name} back="home" />
      <div className="scroll"><div className="page col" style={{ gap: 16 }}>
        {!rep ? <Empty icon={<FileText size={28} />} title="Nothing here yet" body="As you add records, Rohini builds one timeline and a trend for each lab value." /> : (<>
          <section className="card"><h3 className="h3" style={{ marginBottom: 12 }}>Timeline</h3><div className="tl">{rep.timeline.map((e, i) => (<div key={i} className={`ev ${e.kind}`}><div className="xs muted">{e.date}</div><div className="sm">{e.label}</div></div>))}</div></section>
          <section className="grid2">{rep.labs.map((l) => (<div key={l.name} className="card flat"><div className="row"><div className="h3 grow">{l.name}</div><Chip tone={l.flag === "ok" ? "teal" : "gold"}>{l.flag === "ok" ? "In range" : l.flag === "high" ? "Above range" : "Below range"}</Chip></div><div className="xs muted">{l.value} {l.unit} · reference {l.ref}</div><Spark values={l.history} dates={l.dates} flag={l.flag} /></div>))}</section>
        </>)}
      </div></div>
    </div>
  );
}

export function Notifications() {
  const { s, set, go } = useApp();
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title="Notifications" back="home" right={s.notices.some((n) => !n.read) ? <Btn kind="quiet" small onClick={() => set({ notices: s.notices.map((n) => ({ ...n, read: true })) })}><CheckCheck size={16} />Mark all read</Btn> : undefined} />
      <div className="scroll"><div className="page col" style={{ gap: 8 }}>
        {s.notices.length === 0 ? <Empty icon={<Bell size={28} />} title="You're all caught up" body="We'll tell you here when a report is ready." /> :
          s.notices.map((n) => (
            <button key={n.id} className="card flat click row" onClick={() => { set({ notices: s.notices.map((x) => (x.id === n.id ? { ...x, read: true } : x)) }); if (n.route) go(n.route); }}>
              <span style={{ width: 9, height: 9, borderRadius: "50%", background: n.read ? "transparent" : "var(--gold)", flex: "none" }} />
              <div className="grow"><div className="h3">{n.title}</div><div className="sm muted">{n.body}</div><div className="xs faint">{fmtDate(n.ts)} · {fmtTime(n.ts)}</div></div>
            </button>
          ))}
      </div></div>
    </div>
  );
}
