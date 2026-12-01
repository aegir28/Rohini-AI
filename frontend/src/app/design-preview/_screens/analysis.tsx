"use client";
/* eslint-disable react/no-unescaped-entities */
import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, ArrowRight, Check, CloudOff, FileText, Home, RotateCw, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { STAGES } from "../_lib/data";
import { useApp } from "../_lib/store";
import { Btn, Header, Mark, SimTag, fmtTime } from "../_ui/kit";

export function Analysis({ id }: { id: string }) {
  const { s, go, reconnect, retryJob, toast } = useApp();
  const c = s.cases.find((x) => x.id === id);
  const job = s.jobs[id];
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);
  if (!c) return <div className="grow col" style={{ minHeight: 0 }}><Header title="Analysis" back="home" /><div className="page center muted" style={{ padding: 40 }}>This case isn't available for the selected profile.</div></div>;
  const done = c.status === "ready" || job?.state === "done";
  const stage = done ? 5 : job?.stage ?? 1;
  const state = done ? "done" : job?.state ?? "running";
  const pct = Math.round((Math.min(stage, 5) / 5) * 100);
  const last = job?.events[job.events.length - 1];
  const sinceLast = last ? Math.floor((now - last.ts) / 1000) : 0;
  const slow = state === "running" && (s.jobs[id]?.mode === "slow" ? sinceLast > 4 : sinceLast > 12);
  const paused = state === "stalled" || state === "failed";
  return (
    <div className="grow col" style={{ minHeight: 0, position: "relative" }}>
      <Header title={c.title} sub={done ? "Complete" : "Preparing your report"} back="home" right={<SimTag>Simulated events</SimTag>} />
      <div className="scroll"><div className="page col" style={{ gap: 18, maxWidth: 620 }}>
        <div style={{ position: "relative", padding: "12px 0 4px" }}>
          <div className={`orbit ${paused || done ? "paused" : ""}`}>
            <div className="ring" /><div className="ring r2" /><div className="ring r3" />
            <div className="sat s1"><i /></div><div className="sat s2"><i /></div><div className="sat s3"><i /></div>
            <div className="core">{done ? <motion.span initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ type: "spring", damping: 10 }}><Check size={40} strokeWidth={3} /></motion.span> : state === "failed" ? <AlertTriangle size={34} /> : state === "stalled" ? <CloudOff size={34} /> : <Mark size={44} />}</div>
          </div>
          {c.files.slice(0, 3).map((f, i) => (
            <motion.div key={f.name} className="chip docfloat" initial={{ opacity: 0 }} animate={{ opacity: paused ? 0.4 : 1 }} style={{ position: "absolute", top: 30 + i * 70, [i % 2 ? "right" : "left"]: "2%", animationDelay: `${i * 0.7}s`, background: "var(--surface)", maxWidth: 150 }}>
              <FileText size={12} /><span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{f.name}</span>
            </motion.div>
          ))}
        </div>

        <div className="col center" style={{ alignItems: "center", gap: 6 }} aria-live="polite">
          <AnimatePresence mode="wait">
            <motion.h1 key={`${state}-${stage}`} className="h2" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}>
              {done ? "Your report is ready" : state === "failed" ? "We couldn't finish this report" : state === "stalled" ? "Connection lost — your case is safe" : STAGES[Math.min(stage, 5) - 1].title}
            </motion.h1>
          </AnimatePresence>
          <p className="muted sm">{done ? "Open it now, or find it any time under My cases." : state === "failed" ? "Nothing was lost, and your report credit has been returned." : state === "stalled" ? "We'll pick up exactly where we stopped." : STAGES[Math.min(stage, 5) - 1].sub}</p>
        </div>

        <div className="col" style={{ gap: 6 }}>
          <div className="bar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label="Report progress"><i style={{ width: `${pct}%` }} /></div>
          <div className="row xs muted"><span>{done ? "Done" : `Step ${Math.min(stage, 5)} of 5`}</span><span className="grow" /><span>{pct}% · from live job events</span></div>
        </div>

        {state === "stalled" && <div className="callout warn" role="alert"><CloudOff size={18} style={{ flex: "none" }} /><div className="col" style={{ gap: 8 }}><span>Your phone lost its connection. Analysis keeps running safely on our side once you're back online.</span><div className="row wrap"><Btn kind="gold" small onClick={() => { reconnect(id); toast("Reconnected"); }}><RotateCw size={15} />Reconnect</Btn><span className="xs muted">(Simulates your connection returning)</span></div></div></div>}
        {state === "partial" && <div className="callout warn"><AlertTriangle size={18} style={{ flex: "none" }} /><span><b>One document was hard to read.</b> We're continuing with the rest. You'll see a note on the report about what we couldn't use.</span></div>}
        {state === "failed" && <div className="callout danger" role="alert"><AlertTriangle size={18} style={{ flex: "none" }} /><div className="col" style={{ gap: 8 }}><span>Something went wrong while preparing your report. Your information is saved and no credit was used.</span><div className="row wrap"><Btn kind="gold" small onClick={() => retryJob(id)}><RotateCw size={15} />Try again</Btn><Btn kind="quiet" small onClick={() => go("home")}>Back to home</Btn></div></div></div>}
        {slow && <div className="callout teal"><ShieldCheck size={18} style={{ flex: "none" }} /><span>This is taking a little longer than usual. You don't need to wait here — we'll notify you when it's ready.</span></div>}

        <ol className="col" style={{ gap: 0, listStyle: "none", padding: 0, margin: 0 }}>
          {STAGES.map((st, i) => {
            const k = i + 1; const st2 = k < stage || done ? "done" : k === stage ? "now" : "todo";
            return (
              <li key={st.title} className={`stage ${st2}`}>
                <span className="dot">{st2 === "done" ? <Check size={14} strokeWidth={3} /> : st2 === "now" && !paused ? <span className="spin" style={{ width: 10, height: 10, border: "2px solid var(--gold)", borderTopColor: "transparent", borderRadius: "50%" }} /> : null}</span>
                <div><div style={{ fontWeight: 600 }}>{st.title}</div>{st2 === "now" && <div className="xs muted">{st.sub}</div>}</div>
              </li>
            );
          })}
        </ol>

        {job && (
          <details className="card flat sm">
            <summary style={{ cursor: "pointer", fontWeight: 600 }}>Activity</summary>
            <div className="col" style={{ gap: 4, marginTop: 8 }}>{[...job.events].reverse().map((e, i) => <div key={i} className="row xs"><span className="faint" style={{ minWidth: 56 }}>{fmtTime(e.ts)}</span><span>{e.label}</span></div>)}</div>
          </details>
        )}

        <div className="row wrap" style={{ justifyContent: "center", gap: 12 }}>
          {done ? <Btn kind="gold" onClick={() => go(`report/${id}`)}>View your report <ArrowRight size={18} /></Btn> : <Btn kind="ghost" onClick={() => { toast("We'll keep working — find this under My cases"); go("home"); }}><Home size={16} />Keep working in the background</Btn>}
        </div>
        <p className="xs faint center">You can close this screen or the app. Progress is saved with your case and shown here exactly as it happens.</p>
      </div></div>
    </div>
  );
}
